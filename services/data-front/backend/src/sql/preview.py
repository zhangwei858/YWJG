"""ods 数据预览 SQL（脱敏在服务层做）。"""
from __future__ import annotations

from typing import Optional

SENSITIVE_PATTERNS = ("sfzh", "sfzjhm", "dh", "phone", "lxdh", "jtdh", "dhhm", "yb")

# 预览允许的表（白名单，防任意表探测）
PREVIEWABLE = [
    "ods_ba_index", "ods_ba", "ods_diag", "ods_oper", "ods_fee", "ods_fee_yb",
    "ods_balb", "ods_fee_detail", "ods_order", "ods_icu", "ods_blood_trans",
    "ods_mr_doc", "ods_exam_report", "ods_lab_report", "ods_pathology_report",
    "ods_dict_physician", "ods_dict_dept", "ods_infection", "ods_schedule",
    "ods_oper_ext", "ods_drug_ddd", "ods_dip_case", "ods_dip_dept_index",
]


def _is_sensitive(col: str) -> bool:
    c = col.lower()
    return any(p in c for p in SENSITIVE_PATTERNS)


def mask_value(col: str, val) -> Optional[str]:
    """敏感列脱敏、普通列截断；val 为 None 时返回 None（P3-6 返回类型标注修正）。"""
    if val is None:
        return None
    s = str(val)
    if _is_sensitive(col):
        if len(s) > 8:
            return s[:3] + "****" + s[-4:]
        return "****"
    return s[:120]


async def preview_rows(db, table_name: str, page: int, page_size: int = 50):
    return await db.fetch(
        f"SELECT * FROM datafront.{table_name} ORDER BY _id DESC LIMIT $1 OFFSET $2",
        page_size, (page - 1) * page_size,
    )


async def count_rows(db, table_name: str):
    return await db.fetchval(f"SELECT count(*) FROM datafront.{table_name}")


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
