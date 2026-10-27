"""ods 数据预览 SQL（脱敏在服务层做）。

DF-013：敏感列改**显式列名**判定（按 datafront 真实 schema 取证），不再按子串——
改前 `yb`/`dh` 子串把 `fybl`（费用比例）、`yblx`（医保类型）、`ybjg`（医保机构）、
`jybls` 等业务列一起打成 `****`，而 `xm`/`bah`/`dz`/`patient_id` 这些真正的
个人身份字段反而明文。
"""
from __future__ import annotations

import time

# 预览允许的表（白名单，防任意表探测）
PREVIEWABLE = [
    "ods_ba_index", "ods_ba", "ods_diag", "ods_oper", "ods_fee", "ods_fee_yb",
    "ods_balb", "ods_fee_detail", "ods_order", "ods_icu", "ods_blood_trans",
    "ods_mr_doc", "ods_exam_report", "ods_lab_report", "ods_pathology_report",
    "ods_dict_physician", "ods_dict_dept", "ods_infection", "ods_schedule",
    "ods_oper_ext", "ods_drug_ddd", "ods_dip_case", "ods_dip_dept_index",
]

# DF-019：单页最多返回列数（ods_ba 有 217 列，SELECT * 单页可打爆网关）
PREVIEW_MAX_COLUMNS = 80
# 最远可翻到的行（深 OFFSET 走的是全表扫描 + 丢弃，预览没有这个必要）
PREVIEW_MAX_OFFSET = 10000
# 预览行数缓存的 TTL：同步/导入落数后最多 30 秒内看到旧值，换的是每翻一页少一次全表 COUNT
COUNT_CACHE_TTL = 30.0

# 脱敏清单：逐个列名取证（information_schema），新增列须产品/安全复核后再加入，
# 不要图省事改成前缀/子串匹配（DF-013 的成因）。
SENSITIVE_COLUMNS = frozenset({
    # 身份/就诊标识
    "patient_id", "visit_id", "bah", "zyh", "jzh", "jzlsh", "mzh",
    "sfzh", "sfzjhm", "sfzzyjh", "sfzzjhs",
    "psn_no", "setl_id", "mdtrt_id",
    # 姓名：只含患者/联系人；zzys_xm/ysxm 等医生姓名列不在内
    "xm", "hzxm", "lxrxm",
    # 电话
    "dh", "dh2", "dwdh", "lxdh", "jtdh", "dhhm", "phone",
    # 详细住址：省/市/县三级粗粒度行政区保留（区域分析要用），街道与完整地址脱敏
    "dz", "xzz", "hkdz", "csd", "gzdwjdz", "xzz_jd", "hkdz_jd", "csd_jd",
})

_NAME_COLUMNS = frozenset({"xm", "hzxm", "lxrxm"})
_ADDRESS_COLUMNS = frozenset({"dz", "xzz", "hkdz", "csd", "gzdwjdz", "xzz_jd", "hkdz_jd", "csd_jd"})

# 只有字符型列才谈得上"个人信息"；`ods_dip_case.dz` 是 DECIMAL（点数），
# 名字撞上地址列但语义是业务指标，按类型豁免，不脱敏。
_TEXT_TYPES = frozenset({
    "char", "varchar", "tinytext", "text", "mediumtext", "longtext", "enum", "set",
})


def is_sensitive(col: str, data_type: str | None = None) -> bool:
    if col.lower() not in SENSITIVE_COLUMNS:
        return False
    if data_type and data_type.lower() not in _TEXT_TYPES:
        return False
    return True


def mask_value(col: str, val, data_type: str | None = None):
    if val is None:
        return None
    name = col.lower()
    if not is_sensitive(name, data_type):
        # 非敏感列保持原类型（数字/日期不再被 str() 成字符串），超长文本截断
        return val[:120] if isinstance(val, str) else val
    s = str(val)
    if name in _NAME_COLUMNS:
        return s[0] + "*" * max(1, len(s) - 1) if s else s
    if name in _ADDRESS_COLUMNS:
        return s[:6] + "****" if len(s) > 6 else "****"
    if len(s) > 8:
        return s[:3] + "****" + s[-4:]
    return "****"


async def preview_columns(db, table_name: str) -> tuple[list[dict], int]:
    """返回 (投影列, 表总列数)。`_id` 是各 ods 表的首列，天然落在前 N 列内。"""
    from . import views as view_sql

    cols = await view_sql.table_columns(db, table_name)
    total = len(cols)
    return cols[:PREVIEW_MAX_COLUMNS], total


async def preview_rows(db, table_name: str, columns: list[dict],
                       offset: int, limit: int):
    col_list = ", ".join(f"`{c['column_name']}`" for c in columns)
    return await db.fetch(
        f"SELECT {col_list} FROM datafront.{table_name} ORDER BY _id DESC LIMIT $1 OFFSET $2",
        limit, offset,
    )


_count_cache: dict[str, tuple[float, int]] = {}


async def count_rows(db, table_name: str) -> int:
    now = time.monotonic()
    hit = _count_cache.get(table_name)
    if hit is not None and now - hit[0] < COUNT_CACHE_TTL:
        return hit[1]
    total = int(await db.fetchval(f"SELECT count(*) FROM datafront.{table_name}") or 0)
    _count_cache[table_name] = (now, total)
    return total


async def list_preview_tables(db):
    return await db.fetch(
        """
        SELECT table_name AS table_name,
               (SELECT count(*) FROM information_schema.columns c
                WHERE c.table_schema=DATABASE() AND c.table_name=t.table_name) AS col_count
        FROM information_schema.tables t
        WHERE table_schema=DATABASE() AND table_name LIKE 'ods_%'
        ORDER BY table_name
        """
    )
