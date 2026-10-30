"""data-front 同步/导入引擎单测：纯构造函数与取值口径（批次 B7a）。

对应审计条目 DF-001/002/003/005/006/015/016/017/020/022/024/026/032 中"口径可离线判定"的部分。
这里锁的都是**语义**而不是实现细节：keyset 游标必须严格前进、大写源标识符必须可用而
注入形态必须不可用、多值 INSERT 的占位符编号必须连续、类型折算必须拒绝"看着像数字的脏值"。
真库执行（引擎生成的 SQL 落到 datafront.ods_*）与 live 接口断言在 .logs/qa/b7_verify.mjs。
"""
from __future__ import annotations

import datetime as dt
import sys
from decimal import Decimal
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_BACKEND = _ROOT / "services" / "data-front" / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from src.engine import file_importer as fi  # noqa: E402
from src.engine import source_adapter as sa  # noqa: E402
from src.engine import sync_runner as sr  # noqa: E402
from src.engine.value_ops import (  # noqa: E402
    ValueOpError, apply_transform, cast_value, coerce_to_column, dump_value,
    validate_transform,
)


def sql_of(db_type="oracle", obj="CMS_V_BA_CHS", cols=("RELATION_FIELD", "UPDATE_DATE"), **kw):
    return sa.page_sql(db_type, obj, list(cols), **kw)[0]


# =====================================================
# DF-001：源端/目标端双白名单
# =====================================================
def test_uppercase_source_identifiers_are_accepted():
    """种子配置 23 条全大写，白名单不认大写就等于读出来的配置存不回去。"""
    assert sa.IDENT_RE.match("CMS_V_BA_CHS")
    assert sa.IDENT_RE.match("RELATION_FIELD")
    sql = sql_of(obj="CMS_V_BA_CHS", cols=["BA_CHS", "XM"], key_field="BA_CHS", key_value="A1")
    assert "SELECT BA_CHS, XM FROM CMS_V_BA_CHS" in sql
    assert "BA_CHS >" in sql


def test_injection_shapes_rejected():
    for bad in ("A; DROP TABLE x", "a.b", '"quoted"', "1abc", "a b", "a`b", ""):
        with pytest.raises(sa.AdapterError):
            sa.page_sql("oracle", bad, ["OK_COL"])
    for bad in ("OK_COL; --", "`c`", "c d"):
        with pytest.raises(sa.AdapterError):
            sa.page_sql("oracle", "T", [bad])


def test_target_side_stays_lowercase():
    """目标列/表是本地 ods 命名空间，仍只认小写——DF-001 不是把校验整体放宽。"""
    assert sr.PG_IDENT_RE.match("relation_field")
    assert not sr.PG_IDENT_RE.match("RELATION_FIELD")
    with pytest.raises(sr.SyncError):
        sr._pg_safe("Bad_Col")
    with pytest.raises(sr.SyncError):
        sr.multi_upsert_sql("ods_ba", ["Bad_Col"], 1)


# =====================================================
# DF-002/DF-032：keyset 分页与批量写入
# =====================================================
def test_keyset_uses_composite_cursor_and_orders_by_both():
    sql, params = sa.page_sql("oracle", "T", ["C"], wm_field="UPD", wm_value=dt.datetime(2026, 1, 1),
                              key_field="KEY", key_value=Decimal("9"))
    assert "UPD > :p1" in sql
    assert "UPD = :p2" in sql and "KEY > :p3" in sql
    assert sql.index("ORDER BY") < sql.index("OFFSET")
    assert "ORDER BY UPD, KEY" in sql
    assert params == [dt.datetime(2026, 1, 1), dt.datetime(2026, 1, 1), Decimal("9")]


def test_keyset_advances_by_cursor_not_offset_row():
    """页号翻页的痕迹必须彻底消失：改前第二页用 OFFSET n，等值水位的行永远漏拉。"""
    first = sql_of(obj="T", cols=["C"], wm_field="UPD", key_field="KEY", take=10)
    second = sql_of(obj="T", cols=["C"], wm_field="UPD", wm_value=100, key_field="KEY",
                    key_value=7, take=10)
    assert "OFFSET 0 ROWS FETCH NEXT 10" in first and "WHERE" not in first
    assert "UPD >" in second and "KEY >" in second


def test_no_cursor_column_is_rejected():
    with pytest.raises(sa.AdapterError):
        sa.page_sql("oracle", "T", ["C"])


def test_mssql_binds_positionally():
    sql, params = sa.page_sql("mssql", "T", ["C"], key_field="KEY", key_value=5, take=3)
    assert "KEY > %s" in sql and params == [5]
    assert "FETCH NEXT 3 ROWS ONLY" in sql


def test_take_is_clamped():
    assert "FETCH NEXT 1 ROWS ONLY" in sql_of(obj="T", cols=["C"], key_field="K", take=0)
    assert "FETCH FIRST 500 ROWS ONLY" in sa.sample_sql("oracle", "T", 999999)


def test_multi_upsert_placeholder_numbering_is_contiguous():
    import re

    sql = sr.multi_upsert_sql("ods_ba", ["org_id", "source_system", "bah"], 3)
    values_part = sql.split("VALUES")[1].split("ON DUPLICATE")[0]
    assert [int(x) for x in re.findall(r"\$(\d+)", values_part)] == list(range(1, 10))
    assert values_part.count("), (") == 2


def test_multi_upsert_only_excludes_org_id_from_update_set():
    """唯一键成员留在 UPDATE 子句里是空操作，所以写入路径不需要知道哪个列是键（DF-001 根因）。"""
    sql = sr.multi_upsert_sql("ods_ba", ["org_id", "source_system", "bah"], 1)
    head, tail = sql.split("ON DUPLICATE KEY UPDATE")
    assert "AS ywjg_new" in head, "行值引用用 8.0.19 的别名形态，VALUES() 已废弃"
    assert "`source_system`=ywjg_new.`source_system`" in tail
    assert "`bah`=ywjg_new.`bah`" in tail
    assert "org_id`=" not in tail
    with pytest.raises(sr.SyncError):
        sr.multi_upsert_sql("ods_ba", ["a"], 0)


def test_insert_sql_groups_params_per_row():
    sql = sr.insert_sql("ods_diag", ["org_id", "relation_field"], 2)
    assert "VALUES ($1, $2), ($3, $4)" in sql


# =====================================================
# DF-005/DF-020：试跑取样与超时
# =====================================================
def test_sample_sql_never_validates_star_as_a_column():
    """改前 preview 传 columns=["*"] 给逐列白名单，`*` 必不过 → 试跑恒 500。"""
    assert sa.sample_sql("oracle", "CMS_V_BA", 100) == "SELECT * FROM CMS_V_BA FETCH FIRST 100 ROWS ONLY"
    assert sa.sample_sql("mssql", "CMS_V_BA", 10) == "SELECT TOP 10 * FROM CMS_V_BA"
    with pytest.raises(sa.AdapterError):
        sa.sample_sql("oracle", "CMS_V_BA; DROP TABLE x", 10)
    with pytest.raises(sa.AdapterError):
        sa.sample_sql("mysql", "T", 10)


def test_driver_timeouts_are_configured():
    assert sa.CONNECT_TIMEOUT_SECONDS == 10 and sa.QUERY_TIMEOUT_SECONDS == 120
    assert sa.STATEMENT_TIMEOUT_MS == sa.QUERY_TIMEOUT_SECONDS * 1000


def test_oracle_connect_kwargs_match_driver_signature(monkeypatch):
    """DF-020：超时参数名必须逐驱动核对真实签名，不能凭习惯拼。

    `oracledb.connect()` 没有 `connect_timeout`（thin 模式叫 `tcp_connect_timeout`，单位秒），
    传错参数每次建连都 TypeError——本机对 :8007 试跑时实测出现过，症状是"500 + 与网络无关的
    异常文本"，比连不上更难归因。这里拿驱动自己的签名当闸门：装了驱动就能验，不必有 Oracle 实例。
    """
    import inspect

    try:
        import oracledb as real_driver
        accepted = set(inspect.signature(real_driver.connect).parameters)
    except ImportError:  # 驱动未安装时按"符号级"验证仍有意义，退化为跳过
        pytest.skip("oracle 驱动未安装，无法核对 connect() 真实签名")

    sent: dict = {}

    class _Stub:
        @staticmethod
        def connect(**kw):
            sent.update(kw)
            conn = _FakeConn()
            conn.call_timeout = None
            return conn

    monkeypatch.setitem(sys.modules, "oracledb", _Stub)
    conn = sa._connect({"db_type": "oracle", "host": "127.0.0.1", "port": 1521,
                        "service_name": "HIS", "username": "u", "password": "p"})
    assert not set(sent) - accepted, f"驱动不接受的参数 {sorted(set(sent) - accepted)}"
    assert sent["tcp_connect_timeout"] == sa.CONNECT_TIMEOUT_SECONDS
    assert conn.call_timeout == sa.STATEMENT_TIMEOUT_MS


def test_mssql_connect_sets_login_and_query_timeouts(monkeypatch):
    """DF-020：mssql 走 pymssql（`login_timeout` + `timeout`，单位都是秒）。"""
    sent: dict = {}

    class _Stub:
        @staticmethod
        def connect(**kw):
            sent.update(kw)
            return _FakeConn()

    monkeypatch.setitem(sys.modules, "pymssql", _Stub)
    sa._connect({"db_type": "mssql", "host": "127.0.0.1", "port": 1433,
                 "service_name": "HIS", "username": "u", "password": "p"})
    assert sent["login_timeout"] == sa.LOGIN_TIMEOUT_SECONDS
    assert sent["timeout"] == sa.QUERY_TIMEOUT_SECONDS


def test_driver_failures_are_translated_to_adapter_error(monkeypatch):
    """DF-011：源库连不上/查不动必须变成 AdapterError。

    本服务只把 AdapterError 映射成 502；`oracledb.connect()` 失败抛的是驱动自己的
    `OperationalError`，不转译就仍是兜底 handler 的"服务器内部错误"——那正是
    "外部源异常统一裸 500" 这条缺陷的主要症状，live 用 10.255.255.9 复现过。
    """
    class _Boom(Exception):
        pass

    class _Stub:
        OperationalError = _Boom

        @staticmethod
        def connect(**_kw):
            raise _Boom("DPY-6005: cannot connect to database (HOST=10.0.0.9)")

    monkeypatch.setitem(sys.modules, "oracledb", _Stub)
    cfg = {"db_type": "oracle", "host": "10.0.0.9", "port": 1521,
           "service_name": "HISDB", "username": "u", "password": "p"}
    with pytest.raises(sa.AdapterError) as got:
        sa._connect(cfg)
    assert "DPY-6005" in str(got.value)          # 错误码要留着才能定位
    assert type(got.value) is sa.AdapterError    # 不能是驱动异常子类

    sess = sa.SourceSession({"db_type": "oracle"})

    class _BadCursor:
        def execute(self, *_a):
            raise _Boom("ORA-00942: table or view does not exist")

    conn = _FakeConn()
    conn.cursor = lambda: _BadCursor()
    sess._conn = conn
    with pytest.raises(sa.AdapterError, match="ORA-00942"):
        sess.fetch_sample("CMS_V_BRXX")


# =====================================================
# DF-026：整组刷新的关系清单不能被静默截断
# =====================================================
class _FakeCursor:
    def __init__(self, owner):
        self.owner = owner

    def execute(self, sql, params=None):
        self.owner.calls.append((sql, list(params or [])))
        self.owner.row_no += 1

    @property
    def description(self):
        return [("REL",), ("C",)]

    def fetchall(self):
        return [("R%s" % i, 1) for i in range(3)]


class _FakeConn:
    def __init__(self):
        self.calls = []
        self.row_no = 0

    def cursor(self):
        return _FakeCursor(self)

    def close(self):
        pass


def _session(relations):
    sess = sa.SourceSession({"db_type": "oracle"})
    sess._conn = _FakeConn()
    return sess.fetch_relations("T", "RELATION_FIELD", relations), sess._conn.calls


def test_fetch_relations_chunks_whole_list():
    _, calls = _session(list(range(1200)))
    assert len(calls) == 3, "1200 个就诊号应分 3 批 IN 查询，改前只取前 take 个"
    assert [len(p) for _, p in calls] == [500, 500, 200]
    assert all(" IN (" in sql for sql, _ in calls)


def test_fetch_relations_empty_list_does_nothing():
    _, calls = _session([])
    assert calls == []


def test_session_supports_both_context_protocols():
    """DF-032：跑批侧是 `async with open_session(...)`，只实现同步协议会在每次同步第一行 TypeError。"""
    import asyncio

    opened = {"n": 0, "closed": 0}

    def fake_connect(cfg):
        opened["n"] += 1
        conn = _FakeConn()
        conn.call_timeout = 0
        bound_close = conn.close

        def _close():
            opened["closed"] += 1
            bound_close()
        conn.close = _close
        return conn

    original = sa._connect
    sa._connect = fake_connect
    try:
        async def go():
            async with sa.open_session({"db_type": "oracle"}) as s:
                assert isinstance(s, sa.SourceSession)
        asyncio.run(go())
        with sa.open_session({"db_type": "oracle"}):
            pass
    finally:
        sa._connect = original
    assert opened["n"] == 2 and opened["closed"] == 2


# =====================================================
# DF-017/DF-024：取值口径与写入计划
# =====================================================
MAPS = [
    {"source_field": "BA_CHS", "source_type_raw": "VARCHAR2(20)", "target_column": "bah",
     "target_type": "varchar(20)", "transform_type": "direct"},
    {"source_field": "XM", "source_type_raw": "VARCHAR2(50)", "target_column": "xm",
     "target_type": "varchar(50)", "transform_type": "trim"},
    {"source_field": "SFZH", "source_type_raw": "VARCHAR2(30)", "target_column": "sfzh",
     "target_type": "varchar(128)", "transform_type": "encrypt"},
    {"source_field": "FY_HG", "source_type_raw": "VARCHAR2(30)", "target_column": "fy_hg",
     "target_type": "decimal(20,6)", "transform_type": "direct"},
]
TYPES = {"bah": "varchar", "xm": "varchar", "sfzh": "text", "fy_hg": "decimal"}


def test_plan_and_row_values():
    plan = sr._upsert_plan("ods_ba", MAPS, TYPES)
    assert plan["cols"][:4] == ["org_id", "source_system", "sync_batch_id", "is_revoked"]
    assert plan["src"][:4] == [None, None, None, None]
    vals, _ = sr.row_values(plan, {"ba_chs": " A001 ", "xm": " 张三 ", "sfzh": "",
                                   "fy_hg": "12,000"}, 7, "CMS_V_BA")
    assert vals[:4] == [1, "CMS_V_BA", 7, 0]
    assert vals[4] == " A001 "            # direct 不改值
    assert vals[5] == "张三"               # trim
    assert vals[6] == ""                  # 空值不加密
    assert vals[7] == Decimal("12000")     # 脏值折算成真实数值，而不是交给 MySQL 变 12


def test_encrypt_uses_injected_key_and_is_reversible():
    from ywjg_common.security import get_aes

    plan = sr._upsert_plan("ods_ba", MAPS, TYPES)
    idx = plan["cols"].index("sfzh")
    vals, _ = sr.row_values(plan, {"ba_chs": "A", "xm": "甲", "sfzh": "110101199001011234",
                                   "fy_hg": "1"}, 1, "S")
    assert vals[idx] != "110101199001011234"
    assert get_aes().decrypt(vals[idx]) == "110101199001011234"


def test_value_plan_writes_by_target_column():
    """导入路径：值已按目标列折算好，计划里的"源字段"就是目标列。"""
    plan = sr.value_plan("ods_ba", ["bah", "xm"], TYPES)
    assert "is_revoked" not in plan["cols"]
    vals, _ = sr.row_values(plan, {"bah": "B1", "xm": "李四"}, 9, "CMS_V_BRXX")
    assert vals == [1, "CMS_V_BRXX", 9, "B1", "李四"]


def test_bad_type_fails_loudly_instead_of_silent_truncation():
    plan = sr.value_plan("ods_ba", ["fy_hg"], TYPES)
    with pytest.raises(ValueOpError):
        sr.row_values(plan, {"fy_hg": "1万2"}, 1, "S")


def test_dict_transform_rejected_at_config_time():
    with pytest.raises(ValueOpError):
        validate_transform("dict")
    assert validate_transform(None) == "direct"
    assert validate_transform("UPPER") == "upper"
    with pytest.raises(sr.SyncError):
        sr._plan("ods_ba", [{"source_field": "A", "target_column": "a",
                             "transform_type": "dict"}], with_revoked=False)


def test_transform_helpers():
    assert apply_transform(" x ", "upper") == "X"
    assert apply_transform(None, "trim") is None
    with pytest.raises(ValueOpError):
        apply_transform("v", "encrypt")  # 未注入加密器


def test_coerce_only_touches_date_and_number_columns():
    """字符列原样保留（含前后空白）：抹空白是 transform=trim 的语义，不该由引擎替业务做。"""
    assert coerce_to_column(" 文本 ", "varchar", "c") == " 文本 "
    assert coerce_to_column("", "text", "c") == ""
    # 日期/数字列：'' 进这类列在严格模式下本就是错误，空串按 NULL 处理
    assert coerce_to_column("   ", "datetime", "c") is None
    assert coerce_to_column("", "decimal", "c") is None
    assert coerce_to_column("2026/01/09", "datetime", "c") == dt.datetime(2026, 1, 9)
    assert coerce_to_column(dt.date(2026, 1, 9), "datetime", "c") == dt.date(2026, 1, 9)
    assert coerce_to_column(Decimal("1.5"), "decimal", "c") == Decimal("1.5")
    with pytest.raises(ValueOpError):
        coerce_to_column(Decimal("1.5"), "datetime", "c")
    with pytest.raises(ValueOpError):
        coerce_to_column(dt.date(2026, 1, 9), "decimal", "c")


# =====================================================
# DF-002：水位文本按源列类型还原，不再字典序比较
# =====================================================
def test_cast_value_respects_declared_type():
    assert cast_value("2026-01-09 00:00:00", "date") == dt.datetime(2026, 1, 9)
    assert cast_value("123", "number") == Decimal("123")
    assert cast_value("ABC", "varchar2(20)") == "ABC"
    assert cast_value(None, "date") is None
    with pytest.raises(ValueError):
        cast_value("不是日期", "date")


def test_dump_and_cast_roundtrip_for_dates():
    d = dt.datetime(2026, 3, 5, 8, 30, 12)
    assert cast_value(dump_value(d), "timestamp") == d


def test_lexicographic_comparison_would_have_been_wrong():
    """回归锚点：改前 `str(v) > str(max_wm)` 同年不同月会把 2 月判成比 12 月更晚。"""
    assert "2025-2-1 00:00:00" > "2025-12-31 00:00:00"          # 字符串判据：错
    assert not (cast_value("2025-2-1 00:00:00", "date")
                > cast_value("2025-12-31 00:00:00", "date"))     # 类型判据：对


# =====================================================
# DF-003/DF-015/DF-016/DF-022：导入解析与整批校验
# =====================================================
def test_csv_gbk_is_decoded():
    raw = "BA_CHS,XM\nA001,张三\n".encode("gb18030")
    header, records = fi._parse_csv(raw)
    assert header == ["ba_chs", "xm"]
    assert records[0][1]["xm"] == "张三"


def test_csv_utf8_bom_and_blank_tail_rows():
    raw = "BA_CHS,XM\nA001,甲\n\n".encode("utf-8-sig")
    _, records = fi._parse_csv(raw)
    assert len(records) == 1


def test_csv_row_wider_than_header_rejects_whole_file():
    raw = "BA_CHS\nA001,多余\n".encode("utf-8")
    with pytest.raises(fi.ImportError_):
        fi._parse_csv(raw)


def test_xls_is_not_accepted():
    with pytest.raises(fi.ImportError_) as exc:
        fi.parse_file("月度.xls", b"\xd0\xcf\x11\xe0anything")
    assert "xls" in str(exc.value)


def test_xlsx_parsed():
    import io

    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["BA_CHS", "FY_HG", "UPDATE_DATE"])
    ws.append(["A001", 12.5, dt.datetime(2026, 1, 9)])
    ws.append([None, None, None])
    buf = io.BytesIO()
    wb.save(buf)
    header, records = fi.parse_file("月度.xlsx", buf.getvalue())
    assert header == ["ba_chs", "fy_hg", "update_date"]
    assert len(records) == 1 and records[0][0] == 2


def test_check_header_requires_full_mapping_coverage():
    with pytest.raises(fi.ImportError_) as exc:
        fi._check_header(MAPS, ["ba_chs", "xm"])
    assert "SFZH" in str(exc.value)


def test_build_records_line_numbered_errors():
    rows = [(2, {"ba_chs": "A1", "xm": "甲", "sfzh": "1", "fy_hg": "1.5"}),
            (3, {"ba_chs": "A2", "xm": "乙", "sfzh": "2", "fy_hg": "abc"}),
            (4, {"ba_chs": "A3", "xm": " ", "sfzh": "", "fy_hg": "2"})]
    maps = [dict(MAPS[0]), dict(MAPS[1], required_yn=1), dict(MAPS[2]),
            dict(MAPS[3], pk_yn=1)]
    clean, errors = fi.build_records(maps, TYPES, rows)
    assert [r["bah"] for r in clean] == ["A1"]
    assert len(errors) == 2 and errors[1].startswith("第 4 行")


def test_error_sampling_caps_and_stops():
    rows = [(n, {"ba_chs": "A", "xm": "", "sfzh": "1", "fy_hg": "x"})
            for n in range(2, 2 + fi.MAX_ERROR_SAMPLES + 20)]
    maps = [dict(MAPS[3], required_yn=1)]
    _, errors = fi.build_records(maps, {"fy_hg": "decimal"}, rows)
    assert len(errors) == fi.MAX_ERROR_SAMPLES + 1
    assert "上限" in errors[-1]


# =====================================================
# DF-001/DF-024：配置入口的校验口径
# =====================================================
def test_api_uses_two_identifier_namespaces():
    from src.api.v1 import views as vapi
    from src.core.exceptions import ValidationError

    assert vapi._safe_src_ident("CMS_V_BA_CHS", "source_object") == "CMS_V_BA_CHS"
    assert vapi._safe_src_ident("RELATION_FIELD", "uniq_field") == "RELATION_FIELD"
    assert vapi._safe_ident("relation_field", "target_column") == "relation_field"
    for bad_fn, bad in ((vapi._safe_src_ident, "A; DROP TABLE X"),
                        (vapi._safe_src_ident, "SCHEMA.TABLE"),
                        (vapi._safe_ident, "RELATION_FIELD"),
                        (vapi._safe_ident, "col`")):
        with pytest.raises(ValidationError):
            bad_fn(bad, "x")
    with pytest.raises(ValidationError):
        vapi._safe_ident(None, "target_column", required=True)
    assert vapi._safe_src_ident("", "uniq_field") is None


def test_validate_view_state_requires_mode_specific_keys():
    from src.api.v1 import views as vapi
    from src.core.exceptions import ValidationError

    base = {"target_table": "ods_ba", "uniq_field": None, "relation_field": None,
            "watermark_field": None}
    with pytest.raises(ValidationError):
        vapi._validate_view_state({**base, "sync_mode": "incremental"}, [])
    with pytest.raises(ValidationError):
        vapi._validate_view_state({**base, "sync_mode": "full"}, [])
    with pytest.raises(ValidationError):
        vapi._validate_view_state({**base, "sync_mode": "group_refresh"}, [])
    # 键字段填了但没映射（改前一路放行，跑批时才炸）
    with pytest.raises(ValidationError):
        vapi._validate_view_state({**base, "sync_mode": "incremental",
                                   "watermark_field": "UPDATE_DATE",
                                   "uniq_field": "RELATION_FIELD"}, ["BA_CHS"])
    vapi._validate_view_state({**base, "sync_mode": "incremental",
                               "watermark_field": "UPDATE_DATE",
                               "uniq_field": "RELATION_FIELD"},
                              ["BA_CHS", "relation_field", "update_date"])
