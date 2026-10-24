"""data-front 预览数据面单测（批次 B7c：DF-013 脱敏清单 + DF-019 投影/计数缓存）。

DF-013 的成因是"按子串猜敏感"：`yb`/`dh` 让 `fybl`/`yblx` 这类业务列被误伤，
而 `xm`/`bah`/`dz`/`patient_id` 又不在清单里。这里同时钉两个方向——
该脱敏的必须脱敏，不该动的必须原样；并钉住 `ods_dip_case.dz`(DECIMAL) 这类
"名字撞车但语义是业务指标"的列不脱敏。真实表上的口径复核在 .logs/qa/b7c_verify.mjs。
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_BACKEND = _ROOT / "services" / "data-front" / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from src.sql import preview as preview_sql  # noqa: E402


def run(coro):
    return asyncio.run(coro)


class FakeDb:
    """只实现 preview 用到的两个入口，并把 SQL 原样留档供断言。"""

    def __init__(self, columns=None, count=0):
        self.columns = columns or []
        self.count = count
        self.fetch_calls: list[tuple[str, tuple]] = []
        self.fetchval_calls: list[str] = []

    async def fetch(self, sql, *args):
        self.fetch_calls.append((sql, args))
        if "information_schema.columns" in sql:
            return self.columns
        return []

    async def fetchval(self, sql):
        self.fetchval_calls.append(sql)
        return self.count


@pytest.fixture(autouse=True)
def clear_count_cache():
    preview_sql._count_cache.clear()
    yield
    preview_sql._count_cache.clear()


# ---------------- DF-013 脱敏清单 ----------------

@pytest.mark.parametrize("col,val,expected", [
    ("xm", "张三", "张*"),
    ("hzxm", "欧阳娜娜", "欧***"),
    ("lxrxm", "李四", "李*"),
    ("patient_id", "P20260001", "P20****0001"),
    ("visit_id", "V20260001", "V20****0001"),
    ("bah", "BA20260001", "BA2****0001"),
    ("zyh", "ZY2026000000123456", "ZY2****3456"),
    ("jzh", "JZ000000123456", "JZ0****3456"),
    ("sfzh", "330102199001011234", "330****1234"),
    ("sfzjhm", "330102199001011234", "330****1234"),
    ("psn_no", "PSN00000000123", "PSN****0123"),
    ("setl_id", "SETL00000000456", "SET****0456"),
    ("dh", "13800138000", "138****8000"),
    ("dh2", "0571-88889999", "057****9999"),
    ("lxdh", "13900139000", "139****9000"),
])
def test_sensitive_columns_are_masked(col, val, expected):
    assert preview_sql.mask_value(col, val, "varchar") == expected


def test_short_identifier_is_fully_masked():
    assert preview_sql.mask_value("bah", "12345678", "varchar") == "****"
    assert preview_sql.mask_value("sfzh", "123", "varchar") == "****"


def test_address_keeps_only_coarse_prefix():
    assert preview_sql.mask_value("dz", "浙江省杭州市西湖区文三路 100 号 3 幢", "text") == "浙江省杭州市****"
    assert preview_sql.mask_value("xzz", "本院", "text") == "****"
    assert preview_sql.mask_value("csd", "浙江省杭州市西湖区", "varchar") == "浙江省杭州市****"
    # 不超过 6 个字的地址无法保留"粗粒度前缀"，整段掩掉
    assert preview_sql.mask_value("xzz_jd", "北山街道", "varchar") == "****"


@pytest.mark.parametrize("col,val", [
    # 改前被 yb 子串误伤的业务列
    ("fybl", 0.85), ("yblx", "职工医保"), ("ybjg", "杭州市医保"), ("ybjgdm", "H3301"),
    ("ybzffs", "统筹"), ("ybjsdj", "三级"), ("ybjslsh", "JS20260001"),
    ("bryblx", "本地"), ("rybf", "0.8"), ("cybf", "0.2"), ("cyyb", "1"), ("blyb", "0"),
    ("jybls", 3), ("ybdm", "Y01"), ("zzys_yb_code", "DR001"), ("zrhs_yb_code", "DR002"),
    # 改前被 dh 子串误伤的列（真实表里以 dh 结尾的字段）
    ("dhdm", "D01"), ("xmdh", "X9"),
    # 普通业务文本
    ("xmgg", "10mg"), ("diag_name", "2型糖尿病"), ("xmmc", "血常规"),
])
def test_business_columns_pass_through_unmasked(col, val):
    assert preview_sql.mask_value(col, val, "varchar") == val


def test_non_text_type_with_sensitive_name_is_not_masked():
    """ods_dip_case.dz 是 DECIMAL（点数），不是住址文本。"""
    assert preview_sql.is_sensitive("dz", "decimal") is False
    assert preview_sql.mask_value("dz", 123.45, "decimal") == 123.45
    # 同一列名在真表里是 text 时仍然脱敏
    assert preview_sql.mask_value("dz", "浙江省杭州市西湖区文三路", "text") == "浙江省杭州市****"


def test_unknown_type_fails_closed():
    """拿不到类型时宁可多脱敏，也不放明文。"""
    assert preview_sql.is_sensitive("xm", None) is True
    assert preview_sql.mask_value("xm", "张三") == "张*"


def test_non_sensitive_values_keep_type_and_truncate_only_text():
    assert preview_sql.mask_value("fee", 123.45, "decimal") == 123.45
    assert preview_sql.mask_value("age", 42, "int") == 42
    long_text = "长" * 200
    assert preview_sql.mask_value("xmmc", long_text, "varchar") == long_text[:120]
    assert preview_sql.mask_value("xm", None, "varchar") is None


# ---------------- DF-019 列投影 / 计数缓存 ----------------

def test_preview_constants_are_bounded():
    assert preview_sql.PREVIEW_MAX_COLUMNS == 80
    assert preview_sql.PREVIEW_MAX_OFFSET == 10000
    assert preview_sql.COUNT_CACHE_TTL > 0


def test_preview_columns_caps_projection_and_reports_total():
    cols = [{"column_name": f"c{i}", "data_type": "varchar"} for i in range(217)]
    db = FakeDb(columns=cols)
    selected, total = run(preview_sql.preview_columns(db, "ods_ba"))
    assert total == 217
    assert len(selected) == preview_sql.PREVIEW_MAX_COLUMNS
    assert selected == cols[: preview_sql.PREVIEW_MAX_COLUMNS]
    assert selected[0]["column_name"] == "c0"
    assert "information_schema.columns" in db.fetch_calls[0][0]


def test_preview_rows_projects_explicit_columns_not_star():
    db = FakeDb()
    columns = [{"column_name": "_id"}, {"column_name": "xm"}, {"column_name": "fybl"}]
    run(preview_sql.preview_rows(db, "ods_ba", columns, offset=100, limit=50))
    sql, args = db.fetch_calls[0]
    assert "SELECT `_id`, `xm`, `fybl`" in sql
    assert "*" not in sql
    assert "LIMIT $1 OFFSET $2" in sql
    assert args == (50, 100)


def test_count_rows_cached_within_ttl(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(preview_sql.time, "monotonic", lambda: clock[0])
    db = FakeDb(count=1234)

    assert run(preview_sql.count_rows(db, "ods_ba")) == 1234
    clock[0] += preview_sql.COUNT_CACHE_TTL - 0.1
    assert run(preview_sql.count_rows(db, "ods_ba")) == 1234
    assert len(db.fetchval_calls) == 1


def test_count_rows_refetches_after_ttl(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(preview_sql.time, "monotonic", lambda: clock[0])
    db = FakeDb(count=10)

    assert run(preview_sql.count_rows(db, "ods_ba")) == 10
    db.count = 11
    clock[0] += preview_sql.COUNT_CACHE_TTL + 0.1
    assert run(preview_sql.count_rows(db, "ods_ba")) == 11
    assert len(db.fetchval_calls) == 2


def test_count_cache_is_per_table(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(preview_sql.time, "monotonic", lambda: clock[0])
    db = FakeDb(count=7)
    run(preview_sql.count_rows(db, "ods_ba"))
    run(preview_sql.count_rows(db, "ods_diag"))
    assert len(db.fetchval_calls) == 2
