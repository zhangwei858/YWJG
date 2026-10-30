"""data-front 调度 / 对账 / 连接脱敏单测（批次 B7b：DF-007 008 011 018 023 030 031）。

这一批的缺陷几乎都不是"跑不出来"，而是"跑错了也没人知道"：
cron 非法照收、重叠只 log 一行、跳过批次不留痕、后台任务引用即丢、对账把失败批次判成
通过、连接报错把内网拓扑回显给浏览器。所以这里断言的是**留痕与拒绝**——凡是"应当有一条
记录/一个错误码"的地方都用调用记录钉住，DB 读写口径与 live 接口在 .logs/qa/b7b_verify.mjs。
"""
from __future__ import annotations

import asyncio
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_BACKEND = _ROOT / "services" / "data-front" / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from src import checker  # noqa: E402
from src import scheduler as sched  # noqa: E402
from src.api.v1 import connections as conn_api  # noqa: E402
from src.sql import batches as batch_sql  # noqa: E402
from src.sql import views as view_sql  # noqa: E402


def run(fn):
    """asyncio.run 的薄封装：传"返回协程的可调用"，避免各用例混用两种写法。"""
    return asyncio.run(fn())


def settings(**kw):
    base = dict(df_sync_lock_ttl=900, df_sync_max_concurrent=3, df_sync_queue_wait=0)
    base.update(kw)
    return lambda: SimpleNamespace(**base)


def task(**kw):
    base = dict(id=1, task_code="SYNC_BA", view_def_id=7, view_status="live",
                enabled=1, overlap_policy="skip")
    base.update(kw)
    return base


class FakeLocks:
    """set_if_absent 依次返回 results 里的值（用尽后一律 False = 锁一直被占）。"""

    def __init__(self, *results):
        self.results = list(results)
        self.ops: list[tuple] = []

    async def set_if_absent(self, key, token, ttl):
        self.ops.append(("nx", key, token, ttl))
        return self.results.pop(0) if self.results else False

    async def renew(self, key, token, ttl):
        self.ops.append(("renew", key, token, ttl))
        return True

    async def compare_delete(self, key, token):
        self.ops.append(("del", key, token))
        return True


class FakeBatchSql:
    def __init__(self, first_id=501):
        self.created: list[dict] = []
        self.finished: list[dict] = []
        self.first_id = first_id

    async def create_batch(self, db, **kw):
        self.created.append(kw)
        return {"id": self.first_id + len(self.created) - 1}

    async def finish_batch(self, db, **kw):
        self.finished.append(kw)


class FakeTaskSql:
    def __init__(self, *tasks):
        self.tasks = {t["id"]: t for t in tasks}
        self.touched: list[dict] = []
        self.next_run: list[dict] = []

    async def get_sync_task(self, db, task_id):
        return self.tasks.get(task_id)

    async def touch_sync_task_status(self, db, **kw):
        self.touched.append(kw)

    async def enabled_sync_tasks(self, db):
        return list(self.tasks.values())

    async def set_next_run_at(self, db, **kw):
        self.next_run.append(kw)


class DummyHeartbeat:
    def cancel(self):
        pass


def no_heartbeat(monkeypatch):
    """心跳协程在本文件里不需要真跑：占住引用并关闭协程，避免 ResourceWarning。"""
    def spawn(coro, **kw):
        coro.close()
        return DummyHeartbeat()
    monkeypatch.setattr(sched, "spawn", spawn)


# =====================================================
# DF-007：cron 写入口校验（改前只数段数，99 点能落库、注册时才静默跳过）
# =====================================================
@pytest.mark.parametrize("expr", ["0 3 * * *", "*/10 2-6 * * 1-5", "30 1 1 * *"])
def test_valid_cron_is_accepted(expr):
    sched.validate_cron(expr)


@pytest.mark.parametrize("expr", [
    "99 * * * *",      # 小时越界：改前 len==5 通过，PUT 返回"已更新"
    "* 25 * * *",
    "* * * * 8",
    "abc * * * *",
])
def test_out_of_range_cron_is_rejected_at_write_time(expr):
    with pytest.raises(ValueError):
        sched.validate_cron(expr)


@pytest.mark.parametrize("expr", ["* * * *", "* * * * * *", ""])
def test_segment_count_is_strict(expr):
    with pytest.raises(ValueError):
        sched.validate_cron(expr)


def test_parse_cron_maps_five_fields_in_order():
    assert sched._parse_cron("1 2 3 4 5") == {
        "minute": "1", "hour": "2", "day": "3", "month": "4", "day_of_week": "5"}


# =====================================================
# DF-008：overlap_policy 接线（skip 留痕 / queue 有界等待）
# =====================================================
def test_skip_policy_records_a_skipped_batch(monkeypatch):
    locks, bsql, tsql = FakeLocks(False), FakeBatchSql(), FakeTaskSql(task())
    monkeypatch.setattr(sched, "redis_client", locks)
    monkeypatch.setattr(sched, "batch_sql", bsql)
    monkeypatch.setattr(sched, "task_sql", tsql)
    monkeypatch.setattr(sched, "get_settings", settings())
    no_heartbeat(monkeypatch)

    assert run(lambda: sched._run_with_lock(1, "cron")) == {
        "status": "skipped", "reason": "overlap"}
    assert bsql.created[0]["task_id"] == 1 and bsql.created[0]["view_def_id"] == 7
    assert bsql.finished[0]["status"] == "skipped"
    assert "上一批仍在执行" in bsql.finished[0]["error_summary"]
    assert tsql.touched[0]["status"] == "skipped", "跳过必须进任务状态，否则监控页看不出来"


def test_queue_policy_waits_until_the_previous_batch_finishes(monkeypatch):
    locks, bsql, tsql = (FakeLocks(False, False, True), FakeBatchSql(),
                         FakeTaskSql(task(overlap_policy="queue")))
    executed: list[dict] = []

    async def fake_run(t, **kw):
        executed.append(kw)
        return {"status": "success"}

    monkeypatch.setattr(sched, "redis_client", locks)
    monkeypatch.setattr(sched, "batch_sql", bsql)
    monkeypatch.setattr(sched, "task_sql", tsql)
    monkeypatch.setattr(sched, "get_settings", settings(df_sync_queue_wait=5))
    no_heartbeat(monkeypatch)
    monkeypatch.setattr(sched, "run_sync_task", fake_run)
    monkeypatch.setattr(sched, "_QUEUE_POLL_SECONDS", 0.01)
    monkeypatch.setattr(sched, "_semaphore", None)

    assert run(lambda: sched._run_with_lock(1, "cron"))["status"] == "success"
    assert [op[0] for op in locks.ops].count("nx") == 3, "queue 必须重试抢锁而不是直接放弃"
    assert executed and bsql.finished == []


def test_queue_policy_timeout_records_skip(monkeypatch):
    """等待有上限：超时后与 skip 同口径落一条 skipped 批次，绝不让请求永远挂着。"""
    locks, bsql, tsql = (FakeLocks(False), FakeBatchSql(),
                         FakeTaskSql(task(overlap_policy="queue")))
    monkeypatch.setattr(sched, "redis_client", locks)
    monkeypatch.setattr(sched, "batch_sql", bsql)
    monkeypatch.setattr(sched, "task_sql", tsql)
    monkeypatch.setattr(sched, "get_settings", settings(df_sync_queue_wait=0))
    no_heartbeat(monkeypatch)

    assert run(lambda: sched._run_with_lock(1, "manual")) == {
        "status": "skipped", "reason": "overlap"}
    assert "等待 0s" in bsql.finished[0]["error_summary"]


def test_disabled_or_unlive_task_never_touches_the_lock(monkeypatch):
    tsql = FakeTaskSql(task(id=2, enabled=0), task(id=3, view_status="draft"))
    locks, bsql = FakeLocks(True), FakeBatchSql()
    monkeypatch.setattr(sched, "redis_client", locks)
    monkeypatch.setattr(sched, "batch_sql", bsql)
    monkeypatch.setattr(sched, "task_sql", tsql)
    monkeypatch.setattr(sched, "get_settings", settings())
    no_heartbeat(monkeypatch)

    assert run(lambda: sched._run_with_lock(2, "manual"))["reason"] == "disabled"
    assert run(lambda: sched._run_with_lock(3, "manual"))["reason"] == "view_not_live"
    assert locks.ops == [], "不该跑的任务不必占用锁位（会把真正在跑的批次挤成 overlap）"


def test_lock_is_released_with_the_holder_token(monkeypatch):
    locks, tsql = FakeLocks(True), FakeTaskSql(task())
    monkeypatch.setattr(sched, "redis_client", locks)
    monkeypatch.setattr(sched, "batch_sql", FakeBatchSql())
    monkeypatch.setattr(sched, "task_sql", tsql)
    monkeypatch.setattr(sched, "get_settings", settings())
    no_heartbeat(monkeypatch)

    async def fake_run(t, **kw):
        raise RuntimeError("批次内异常")

    monkeypatch.setattr(sched, "run_sync_task", fake_run)
    monkeypatch.setattr(sched, "_semaphore", None)

    with pytest.raises(RuntimeError):
        run(lambda: sched._run_with_lock(1, "cron"))
    kinds = [op[0] for op in locks.ops]
    assert kinds == ["nx", "del"], "异常路径也必须放锁（否则下一批永久 overlap）"
    assert locks.ops[0][2] == locks.ops[1][2], "释放用的是占锁时的 token：CAS 而非盲删"


# =====================================================
# DF-023：后台任务引用 + DF-031 手动触发留痕
# =====================================================
def test_spawn_keeps_a_strong_reference_and_logs_the_failure(monkeypatch):
    records: list[str] = []
    monkeypatch.setattr(sched.logger, "error", lambda msg, *a: records.append(msg % a))

    async def boom():
        raise RuntimeError("同步炸了")

    async def main():
        task_obj = sched.spawn(boom(), name="qa-spawn")
        assert task_obj in sched._background_tasks, "引用即丢的 create_task 会被 GC 回收"
        with pytest.raises(RuntimeError):
            await task_obj
        return task_obj

    run(main)
    assert "qa-spawn" in records[0] and "同步炸了" in records[0]


def test_trigger_sync_now_creates_the_queued_batch_first(monkeypatch):
    bsql, spawned = FakeBatchSql(first_id=812), []
    monkeypatch.setattr(sched, "batch_sql", bsql)
    monkeypatch.setattr(sched, "task_sql", FakeTaskSql(task()))
    monkeypatch.setattr(sched, "spawn", lambda coro, **kw: spawned.append((coro, kw)))

    assert run(lambda: sched.trigger_sync_now(1)) == 812
    assert bsql.created[0]["status"] == "queued", "排队期间就得有行可看，且不能冒充 running"
    assert bsql.created[0]["trigger_type"] == "manual"
    coro, kw = spawned[0]
    assert kw["name"] == "df-sync-1"
    coro.close()  # 协程不执行，交给 live 侧跑真链路


def test_trigger_sync_now_rejects_an_unknown_task(monkeypatch):
    monkeypatch.setattr(sched, "task_sql", FakeTaskSql())
    monkeypatch.setattr(sched, "batch_sql", FakeBatchSql())
    with pytest.raises(LookupError):
        run(lambda: sched.trigger_sync_now(999))


# =====================================================
# DF-031：next_run_at 回写 + 崩溃批次回收
# =====================================================
def test_reload_jobs_reports_failed_crons_and_writes_next_run(monkeypatch):
    """改前返回 len(tasks)：非法 cron 被 warning 跳过后界面仍显示"全部在跑"。"""
    from apscheduler.schedulers.asyncio import AsyncIOScheduler

    scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
    tsql = FakeTaskSql(task(id=1, cron_expr="0 3 * * *"),
                       task(id=2, task_code="SYNC_BAD", cron_expr="99 * * * *"))
    monkeypatch.setattr(sched, "_scheduler", scheduler)
    monkeypatch.setattr(sched, "task_sql", tsql)

    async def main():
        scheduler.start()
        try:
            return await sched.reload_jobs()
        finally:
            scheduler.shutdown(wait=False)

    registered, failures = run(main)
    assert registered == 1
    assert failures == [{"task_code": "SYNC_BAD", "error": failures[0]["error"]}]
    assert failures[0]["error"], "失败原因要能回给界面，不是只进日志"
    assert tsql.next_run[0]["task_id"] == 1
    assert tsql.next_run[0]["next_run_at"], "next_run_at 改前只有 SELECT，永远显示 null"


def test_reload_jobs_is_a_no_op_before_startup(monkeypatch):
    monkeypatch.setattr(sched, "_scheduler", None)
    assert run(lambda: sched.reload_jobs()) == (0, [])


def test_next_run_of_handles_unscheduled_job():
    assert sched._next_run_of(SimpleNamespace(next_run_time=None)) is None
    import datetime as dt
    assert sched._next_run_of(
        SimpleNamespace(next_run_time=dt.datetime(2026, 10, 23, 3, 0, 0))
    ) == "2026-10-23 03:00:00"


class ExecDb:
    def __init__(self, status):
        self.status = status
        self.calls: list[str] = []

    async def execute(self, sql, *a):
        self.calls.append(sql)
        return self.status


@pytest.mark.parametrize("status,expected", [
    ("UPDATE 3", 3), ("UPDATE 0", 0), ("", 0), ("ERROR", 0),
])
def test_reclaim_zombie_batches_returns_a_row_count(monkeypatch, status, expected):
    """返回 int 而不是状态串：改前 `if reclaimed:` 对 "UPDATE 0" 也成立，
    每次重启都记一条"回收了 N 条"的告警。"""
    monkeypatch.setattr(sched, "batch_sql", SimpleNamespace(
        mark_zombie_batches=lambda db: _ret(status)))
    assert run(lambda: sched.reclaim_zombie_batches()) == expected


async def _ret(status):
    return status


def test_zombie_reclaim_only_touches_datafront_own_batches(monkeypatch):
    """消费批次由其它服务执行，它们的 running 是别人的现场，不能替人收尾。"""
    db = ExecDb("UPDATE 0")
    monkeypatch.setattr(sched, "db", db)
    run(lambda: sched.reclaim_zombie_batches())
    sql = " ".join(db.calls[0].split())
    assert "status IN ('running', 'queued')" in sql
    assert "task_type IN ('sync', 'import')" in sql


# =====================================================
# DF-011：源库异常 → 502，且带 trace_id
# =====================================================
def test_adapter_error_maps_to_502_with_trace_id():
    from fastapi import FastAPI
    from starlette.testclient import TestClient

    from src.core.exceptions import register_exception_handlers, register_service_handlers
    from src.engine.source_adapter import AdapterError
    from ywjg_common import audit_context as ac

    app = FastAPI()
    register_exception_handlers(app)
    register_service_handlers(app)
    ac.add_audit_middleware(app)

    @app.get("/boom")
    async def boom():
        raise AdapterError("ORA-12541: TNS:no listener")

    resp = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert resp.status_code == 502
    assert "源库交互失败" in resp.json()["message"]
    assert "ORA-12541" in resp.json()["message"], "上游错误码要留着，运维靠它定位"
    assert resp.json()["data"]["trace_id"] == resp.headers["X-Trace-Id"]


def test_adapter_error_502_body_is_redacted_of_asset_info():
    """DF-030 的脱敏口径要同时盖住 502 响应体：驱动原文常带完整 TNS 串。

    连接测试的消息落库前脱敏了，但 AdapterError → 502 是第二个回显面（DF-011 新增），
    漏了这一步等于把内网拓扑换了条路继续送出去。
    """
    from fastapi import FastAPI
    from starlette.testclient import TestClient

    from src.core.exceptions import register_exception_handlers, register_service_handlers
    from src.engine.source_adapter import AdapterError
    from ywjg_common import audit_context as ac

    app = FastAPI()
    register_exception_handlers(app)
    register_service_handlers(app)
    ac.add_audit_middleware(app)

    @app.get("/boom")
    async def boom():
        raise AdapterError(
            "ORA-12541: TNS:no listener at "
            "(DESCRIPTION=(ADDRESS=(PROTOCOL=TCP)(HOST=10.0.0.9)(PORT=1521))"
            "(CONNECT_DATA=(SERVICE_NAME=HISDB))) user=ZS_ADMIN")

    msg = TestClient(app, raise_server_exceptions=False).get("/boom").json()["message"]
    for leak in ("10.0.0.9", "1521", "HISDB", "ZS_ADMIN"):
        assert leak not in msg, f"502 响应体泄露资产信息 {leak}：{msg}"
    assert "ORA-12541" in msg, "去掉错误码就失去了定位能力"


def test_unknown_exception_still_maps_to_500_not_502():
    """专属 handler 只接管 AdapterError：不能把兜底口径一起改掉。"""
    from fastapi import FastAPI
    from starlette.testclient import TestClient

    from src.core.exceptions import register_exception_handlers

    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom")
    async def boom():
        raise ValueError("本地错误")

    r = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert r.status_code == 500 and r.json()["code"] == 500


# =====================================================
# DF-018：对账口径（失败批次 N/A / 行数相等 / 用目标列查重复）
# =====================================================
class CheckDb:
    def __init__(self, batch=None, view=None, counts=()):
        self.batch, self.view = batch, view
        self.counts = list(counts)
        self.val_sql: list[str] = []

    async def fetchrow(self, sql, *a):
        if "df_batch" in sql:
            return self.batch
        if "df_view_def" in sql:
            return self.view
        if "ods_ba_index" in sql:
            return {"ba_zfy": None, "detail_sum": None}
        raise AssertionError(f"未预期的 fetchrow：{sql}")

    async def fetchval(self, sql, *a):
        self.val_sql.append(" ".join(sql.split()))
        return self.counts.pop(0) if self.counts else 0


class SaveRecorder:
    def __init__(self):
        self.saved: list[dict] = []

    async def add_check_result(self, db, **kw):
        self.saved.append(kw)


class ViewSqlStub:
    def __init__(self, unique_key=(), maps=()):
        self.unique_key, self.maps = list(unique_key), list(maps)
        self.maps_called = 0

    async def first_unique_key(self, db, table):
        return list(self.unique_key)

    async def list_field_maps(self, db, view_def_id):
        self.maps_called += 1
        return list(self.maps)


def _view(**kw):
    base = dict(id=7, target_table="ods_ba", uniq_field="RELATION_FIELD")
    base.update(kw)
    return base


def _batch(**kw):
    base = dict(id=501, status="success", view_def_id=7, rows_upserted=10)
    base.update(kw)
    return base


def _check(monkeypatch, db, view_sql_stub, saved):
    monkeypatch.setattr(checker, "db", db)
    monkeypatch.setattr(checker, "batch_sql", saved)
    monkeypatch.setattr(checker, "view_sql", view_sql_stub)
    return run(lambda: checker.check_batch(db.batch["id"]))


@pytest.mark.parametrize("status", ["failed", "skipped", "running"])
def test_non_success_batch_is_na_and_writes_nothing(monkeypatch, status):
    """改前 status!='success' 时 ok=True：失败批次反而"对账通过"。"""
    saved, db = SaveRecorder(), CheckDb(batch=_batch(status=status))
    results = _check(monkeypatch, db, ViewSqlStub(), saved)
    assert results[0]["passed"] is None and status in results[0]["note"]
    assert saved.saved == [], "N/A 不写 df_check_result，列表里不能混进假结论"


def test_row_count_requires_exact_match(monkeypatch):
    saved = SaveRecorder()
    db = CheckDb(batch=_batch(), view=_view(), counts=[12])
    results = _check(monkeypatch, db, ViewSqlStub(unique_key=["org_id", "relation_field"]), saved)
    assert results[0]["passed"] is False, "改前 actual>=expect 只防少写，多挂的行照样通过"
    assert saved.saved[0]["check_type"] == "row_count"
    assert saved.saved[0]["passed"] == 0


def test_dup_check_groups_by_target_columns_not_source_names(monkeypatch):
    """B7a 遗留：GROUP BY 用了 HIS 大写源字段名，目标表里根本没这列。"""
    saved = SaveRecorder()
    db = CheckDb(batch=_batch(), view=_view(), counts=[10, 0])
    results = _check(monkeypatch, db,
                     ViewSqlStub(unique_key=["org_id", "relation_field"]), saved)
    dup_sql = db.val_sql[1]
    assert "GROUP BY `org_id`, `relation_field`" in dup_sql
    assert "RELATION_FIELD" not in dup_sql
    assert results[1]["check_type"] == "uniq_dup" and results[1]["passed"] is True
    assert saved.saved[1]["passed"] == 1


def test_dup_check_keeps_org_id(monkeypatch):
    """去掉租户列会把"不同院区同病案号"判成重复：真实唯一键必须原样使用。"""
    stub = ViewSqlStub(unique_key=["org_id", "relation_field"])
    monkeypatch.setattr(checker, "view_sql", stub)
    assert run(lambda: checker._dup_key_columns(_view())) == ["org_id", "relation_field"]
    assert stub.maps_called == 0, "有真实唯一键就不必回退到映射列"


def test_dup_check_falls_back_to_the_mapped_target_column(monkeypatch):
    """表上没有唯一索引时，用 uniq_field 映射后的目标列，而不是源字段名。"""
    db = CheckDb(batch=_batch(), view=_view(), counts=[10, 2])
    stub = ViewSqlStub(maps=[{"source_field": "RELATION_FIELD", "target_column": "relation_field"}])
    saved = SaveRecorder()
    results = _check(monkeypatch, db, stub, saved)
    assert stub.maps_called == 1
    assert results[1]["note"] == "按 (relation_field) 查重"
    assert "GROUP BY `relation_field`" in db.val_sql[1]
    assert results[1]["passed"] is False, "有 2 组重复必须判不过"


def test_dup_check_is_na_without_any_key(monkeypatch):
    db = CheckDb(batch=_batch(), view=_view(uniq_field=None), counts=[10])
    results = _check(monkeypatch, db, ViewSqlStub(), SaveRecorder())
    assert results[1]["passed"] is None
    assert "无可用唯一键" in results[1]["note"]


def test_engine_results_use_the_stored_column_names(monkeypatch):
    """POST /check 与 GET /checks 必须同一份字段名：改前一个回 {check, expect}、
    一个回 {check_type, expect_value}，弹窗执行完检查反而整列空白。"""
    db = CheckDb(batch=_batch(), view=_view(), counts=[10, 0])
    results = _check(monkeypatch, db,
                     ViewSqlStub(unique_key=["org_id", "relation_field"]), SaveRecorder())
    assert len(results) == 2
    for item in results:
        assert {"check_type", "passed", "expect_value", "actual_value"} <= set(item)


def test_check_result_write_is_an_upsert():
    """重复点"执行对账"覆盖同一行（唯一键由 V5 建立），不再累出一份。"""
    db = ExecDb("INSERT 0 1")
    run(lambda: batch_sql.add_check_result(
        db, batch_id=501, check_type="row_count", passed=1,
        expect_value="1", actual_value="1", diff_detail_json=None))
    sql = " ".join(db.calls[0].split())
    assert "ON DUPLICATE KEY UPDATE" in sql
    assert "passed=VALUES(passed)" in sql


# =====================================================
# DF-033：目标表真实唯一键 / DDL 历史去重
# =====================================================
def test_first_unique_key_returns_the_whole_composite_index_in_order():
    """DF-033 的核心：种子 ods_dip_case 的真实唯一键是 (org_id, bah, jzh)，
    生成 DDL 时只取单列会建出更宽的约束，照草稿写的迁移会撞 1062。"""
    rows = [
        {"index_name": "uk_case", "column_name": "org_id", "seq": 1},
        {"index_name": "uk_case", "column_name": "bah", "seq": 2},
        {"index_name": "uk_case", "column_name": "jzh", "seq": 3},
    ]

    class Db:
        async def fetch(self, sql, *a):
            return rows

    assert run(lambda: view_sql.first_unique_key(Db(), "ods_dip_case")) == ["org_id", "bah", "jzh"]


def test_unique_key_query_only_accepts_non_unique_primary_indexes():
    """information_schema 侧的口径闸门：普通索引/主键都不算幂等键。"""
    class Db:
        def __init__(self):
            self.sql = ""

        async def fetch(self, sql, *a):
            self.sql = " ".join(sql.split())
            return []

    db = Db()
    run(lambda: view_sql.table_unique_key(db, "ods_ba"))
    assert "non_unique = 0" in db.sql and "index_name <> 'PRIMARY'" in db.sql
    assert "ORDER BY index_name, seq_in_index" in db.sql


def test_first_unique_key_is_empty_without_a_unique_index():
    class Db:
        async def fetch(self, sql, *a):
            return []

    assert run(lambda: view_sql.first_unique_key(Db(), "ods_x")) == []


@pytest.mark.parametrize("status,inserted", [
    ("INSERT 0 1", True), ("INSERT 0 0", False), ("INSERT", False),
])
def test_add_ddl_history_reports_whether_the_hash_was_new(status, inserted):
    """INSERT IGNORE 的成功/忽略要按影响行数判定，不能看状态串结尾（"INSERT 0 11" 会误判）。"""
    db = ExecDb(status)
    assert run(lambda: view_sql.add_ddl_history(
        db, view_def_id=7, target_table="ods_ba", ddl_content="CREATE TABLE x",
        ddl_hash="0" * 64)) is inserted
    assert "INSERT IGNORE" in " ".join(db.calls[0].split())


# =====================================================
# DF-030：连接报错脱敏（错误码保留，资产信息抹掉）
# =====================================================
def test_mask_error_blanks_oracle_tns_asset_but_keeps_the_code():
    conn = {"host": "his-db.internal", "port": 1521, "service_name": "ORCL", "username": "hisread"}
    msg = ("ORA-12541: TNS:no listener (DESCRIPTION=(ADDRESS=(PROTOCOL=TCP)"
           "(HOST=his-db.internal)(PORT=1521))(CONNECT_DATA=(SERVICE_NAME=ORCL)))")
    out = conn_api._mask_error(msg, conn)
    for secret in ("his-db.internal", "1521", "ORCL", "hisread"):
        assert secret not in out, secret
    assert "ORA-12541" in out, "错误码不是资产信息，抹掉等于让运维瞎猜"


def test_mask_error_blanks_url_and_credentials():
    out = conn_api._mask_error(
        "无法连接 mssql://sa:Passw0rd@10.0.0.9:1433/HISDB (errno 18456)")
    assert "Passw0rd" not in out and "10.0.0.9" not in out and "HISDB" not in out
    assert "18456" in out


def test_mask_error_blanks_explicit_conn_values():
    conn = {"host": "10.0.0.9", "port": 1433, "service_name": "HISDB", "username": "zhangsan"}
    out = conn_api._mask_error("Login failed for zhangsan on 10.0.0.9:1433 db HISDB", conn)
    for secret in ("zhangsan", "10.0.0.9", ":1433", "HISDB"):
        assert secret not in out, secret


def test_mask_error_truncates_and_never_returns_empty():
    assert conn_api._mask_error("") == "连接失败"
    assert len(conn_api._mask_error("X" * 900)) == 200


def test_conn_public_masks_the_stored_message():
    row = {"id": 1, "conn_name": "HIS", "host": "10.0.0.9", "port": 1521,
           "service_name": "ORCL", "username": "hisread",
           "last_test_msg": "ORA-01017: invalid username/password; HOST=10.0.0.9"}
    out = conn_api._conn_public(row)
    assert "10.0.0.9" not in out["last_test_msg"]
    assert "ORA-01017" in out["last_test_msg"]
    assert out["conn_name"] == "HIS", "只抹报错文本，连接名等运营字段照旧可看"


class _AuditTx:
    """事务连接：故意**不**提供 set_user_context。

    共享层的姿势是 `db.set_user_context(conn, ...)`；写成 `conn.set_user_context(...)`
    会抛 AttributeError，而这段外面正好套着"审计失败不阻断业务写入"的 except——
    live 复验就是这样一条审计都没落库、接口却照样回"已创建"。夹具缺这个属性，姿势错了就测得出来。
    """

    def __init__(self):
        self.ops: list[tuple] = []

    async def execute(self, sql, *args):
        self.ops.append((" ".join(sql.split()), args))


class _AuditDb:
    def __init__(self):
        self.tx = _AuditTx()
        self.contexts: list[tuple] = []

    async def set_user_context(self, conn, user_id, user_name=None, module=None, *, role=None):
        self.contexts.append((conn, user_id, user_name, module, role))


def _fake_audit_db():
    fake = _AuditDb()

    @asynccontextmanager
    async def _tx():
        yield fake.tx

    fake.transaction = _tx
    return fake


def test_connection_audit_uses_the_shared_context_api(monkeypatch):
    fake = _fake_audit_db()
    monkeypatch.setattr(conn_api, "db", fake)
    user = SimpleNamespace(user_id=9, username="op_zhang", role_code="ADMIN")
    run(lambda: conn_api._audit_change(
        user=user, action="CREATE", conn_id=13, before=None,
        after={"id": 13, "conn_name": "HIS", "password_changed": True}))
    assert fake.contexts == [(fake.tx, 9, "op_zhang", "df_connection", "ADMIN")]
    sql, args = fake.tx.ops[0]
    assert "CALL public.sp_audit_log" in sql
    assert args[:4] == ("datafront", "CREATE", "df_connection", "13")
    assert json.loads(args[5])["conn_name"] == "HIS"


def test_connection_audit_carries_no_credential(monkeypatch):
    fake = _fake_audit_db()
    monkeypatch.setattr(conn_api, "db", fake)
    user = SimpleNamespace(user_id=9, username="op_zhang", role_code="ADMIN")
    run(lambda: conn_api._audit_change(
        user=user, action="UPDATE", conn_id=13,
        before={"id": 13, "conn_name": "HIS", "password_changed": False},
        after={"id": 13, "conn_name": "HIS", "password_changed": True}))
    blob = " ".join(str(a) for a in fake.tx.ops[0][1])
    for forbidden in ("password_enc", "Passw0rd", '"password":'):
        assert forbidden not in blob, "审计表不能变成第二个凭据存放点"
    assert "password_changed" in blob


# =====================================================
# DF-014：预览上限与视图分页口径（SQL 侧闸门）
# =====================================================
def test_view_listing_is_paginated():
    db = ExecDb("SELECT 0")

    class FetchDb(ExecDb):
        def __init__(self):
            super().__init__("SELECT 0")
            self.rows: list[tuple] = []

        async def fetch(self, sql, *a):
            self.rows.append((" ".join(sql.split()), a))
            return []

        async def fetchrow(self, sql, *a):
            self.rows.append((" ".join(sql.split()), a))
            return {"total": 0}

    fd = FetchDb()
    run(lambda: view_sql.list_views(fd, "live", offset=50, limit=25))
    sql, args = fd.rows[0]
    assert "LIMIT $2 OFFSET $3" in sql and args == ("live", 25, 50)

    run(lambda: view_sql.count_views(fd, "live"))
    assert "COUNT(*)" in fd.rows[1][0]


def test_batch_listing_offset_follows_the_page_size():
    class FetchDb(ExecDb):
        async def fetch(self, sql, *a):
            self.calls.append(" ".join(sql.split()))
            return []

    fd = FetchDb("SELECT 0")
    run(lambda: batch_sql.list_batches(fd, task_type="sync", offset=200, limit=100))
    assert "LIMIT $3 OFFSET $4" in fd.calls[0]
