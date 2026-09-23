#!/usr/bin/env python3
"""生成 datafront 域 ods 贴源表 DDL（PG 方言，落 tools/mysql-migration/archive/migration_pg/data-front/ 存档）。

从《外部对接文档/YWJG数据对接接口规范.xlsx》读取 23 个视图/接口的字段清单，
按《docs/data-front服务设计方案.md》4.2 节规则生成建表 SQL：
- 技术列：_id/org_id/source_system/sync_batch_id/synced_at/is_revoked
- 业务列：源字段名（小写），Oracle 类型归一化为 PG 类型
- 主表/字典表：UNIQUE(org_id, 幂等键)；明细表（group_refresh）：无 UNIQUE + 关联索引
- 分区策略（ods_fee_detail/lab_report/mr_doc 按年）：V2 暂不分区，数据量增长后走 expand migration

本脚本仍产出 PG 方言，只写上述 PG 存档；MySQL 侧的 ods 表已由
tools/mysql-migration/ddl_convert.py 从该存档转换并折进 V1__mysql_baseline.sql，
不要把手写 DDL 直接放进 db/migration/（Runner 会照原样对 MySQL 执行）。

用法：
  python3 外部对接文档/生成ods库表migration.py            # 生成 PG 版 V2 到 archive/migration_pg/
  python3 外部对接文档/生成ods库表migration.py --inspect  # 仅打印各视图字段清单（核对 uniq 键用）
  # 改动后重新折进 MySQL 基线：
  #   python3 tools/mysql-migration/ddl_convert.py \
  #     tools/mysql-migration/archive/migration_pg/data-front/V1__datafront_meta.sql \
  #     tools/mysql-migration/archive/migration_pg/data-front/V2__ods_tables.sql \
  #     --out services/data-front/backend/db/migration --strict
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
SRC_XLSX = ROOT / "外部对接文档" / "YWJG数据对接接口规范.xlsx"
OUT_SQL = ROOT / "tools" / "mysql-migration" / "archive" / "migration_pg" / "data-front" / "V2__ods_tables.sql"

IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,62}$")

# sheet 名 → (ods 表名, uniq 列 or None, group 关联列 or None)
TABLE_MAP: dict[str, tuple[str, list[str] | None, list[str] | None]] = {
    "CMS_V_BA_INDEX": ("ods_ba_index", ["RELATION_FIELD"], None),
    "基本信息视图CMS_V_BA_CHS": ("ods_ba", ["RELATION_FIELD"], None),
    "诊断视图CMS_V_DIAG_CHS": ("ods_diag", None, ["RELATION_FIELD", "DIAG_SEQ"]),
    "手术视图CMS_V_OPER_CHS": ("ods_oper", None, ["RELATION_FIELD", "OPER_SEQ"]),
    "首页费用视图CMS_V_FEE": ("ods_fee", None, ["RELATION_FIELD"]),
    "清单费用视图CMS_V_FEE_YB": ("ods_fee_yb", None, ["RELATION_FIELD"]),
    "病案列表视图CMS_V_BALB": ("ods_balb", ["RELATION_FIELD"], None),
    "住院费用视图CMS_V_FY": ("ods_fee_detail", None, ["RELATION_FIELD"]),
    "医嘱视图CMS_V_YZ": ("ods_order", None, ["RELATION_FIELD"]),
    "重症监护视图CMS_V_ICU": ("ods_icu", None, ["RELATION_FIELD"]),
    "输血视图CMS_V_BLOODTRANS": ("ods_blood_trans", None, ["RELATION_FIELD"]),
    "全病案视图CMS_V_QBA": ("ods_mr_doc", ["UNIQ_FIELD"], None),
    "检查报告视图CMS_V_JCBG": ("ods_exam_report", ["UNIQ_FIELD"], None),
    "检验报告视图CMS_V_JYBG": ("ods_lab_report", ["UNIQ_FIELD"], None),
    "病理检查报告视图CMS_V_BLJCBG": ("ods_pathology_report", ["UNIQ_FIELD"], None),
    "DICT_USER": ("ods_dict_physician", ["YSDM"], None),
    "DICT_DEPT": ("ods_dict_dept", ["KSDM"], None),
    "院感事件视图CMS_V_YG": ("ods_infection", ["YGBH"], None),
    "排班视图CMS_V_SCHEDULE": ("ods_schedule", ["UNIQ_FIELD"], None),
    "手术扩展视图CMS_V_OPER_HG": ("ods_oper_ext", None, ["RELATION_FIELD", "OPER_SEQ"]),
    "药品字典视图CMS_V_DRUG_DDD": ("ods_drug_ddd", ["YPBM"], None),
    "绩效回传-CMS_V_BRXX": ("ods_dip_case", ["bah", "jzh"], None),
    "绩效回传-CMS_V_KSZS": ("ods_dip_dept_index", ["ksbm", "stat_time"], None),
}

TECH_COLS = [
    ("_id", "BIGSERIAL PRIMARY KEY"),
    ("org_id", "BIGINT NOT NULL DEFAULT 1"),
    ("source_system", "VARCHAR(64)"),
    ("sync_batch_id", "BIGINT"),
    ("synced_at", "TIMESTAMPTZ DEFAULT now()"),
    ("is_revoked", "SMALLINT NOT NULL DEFAULT 0"),
]


def norm_type(raw: str) -> str:
    """Oracle/MSSQL 类型 → PG 类型（宽松归一）。"""
    s = (raw or "").strip().lower()
    m = re.match(r"^(?:var|nvar)?char2?\s*\(\s*(\d+)\s*(?:\s*(?:char|byte))?\)$", s)
    if m:
        n = int(m.group(1))
        if n < 1:
            return "text"  # 源文档异常长度（如 varchar2(0)）降级为 text
        return f"varchar({min(n, 60000)})" if n <= 60000 else "text"
    if re.match(r"^(?:n?var)?char2?$", s):
        return "varchar(255)"
    m = re.match(r"^number(?:\s*\(\s*(\d+)\s*(?:,\s*(\d+))?\s*\))?$", s)
    if m:
        if m.group(1):
            return f"numeric({m.group(1)},{m.group(2) or 0})"
        return "numeric"
    if re.match(r"^(?:decimal|numeric)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)$", s):
        mm = re.match(r"^(?:decimal|numeric)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)$", s)
        return f"numeric({mm.group(1)},{mm.group(2)})"
    if re.match(r"^(?:decimal|numeric|float|double|real|int|integer|bigint|smallint)", s):
        return "numeric"
    if s in ("date", "datetime", "timestamp", "timestamp(6)", "datetime2"):
        return "timestamptz"
    if s in ("clob", "text", "longtext", "nclob"):
        return "text"
    return "text"


def read_sheet(ws) -> list[tuple[str, str]]:
    """读取字段（字段名, 原始类型）。兼容 3 种列头布局与无表头 sheet。"""
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    header = rows[0]
    type_idx = None
    hdr_cells = [str(c).strip() if c else "" for c in header]
    if any(h for h in hdr_cells):  # 有表头行
        for i, h in enumerate(hdr_cells):
            if h in ("类型", "数据类型") or h.endswith("类型"):
                type_idx = i
                break
        if type_idx is None:
            type_idx = 1
        data = rows[1:]
    else:  # 无表头（DICT_DEPT）：字段名第 0 列，类型第 1 列
        type_idx = 1
        data = rows
    fields: list[tuple[str, str]] = []
    for r in data:
        if not r:
            continue
        name = str(r[0]).strip() if r[0] is not None else ""
        if not IDENT_RE.match(name):
            continue  # 跳过尾注/说明/中文行
        raw_type = ""
        if type_idx < len(r) and r[type_idx] is not None:
            raw_type = str(r[type_idx]).strip()
        fields.append((name, raw_type or "text"))
    return fields


def build_ddl() -> str:
    wb = openpyxl.load_workbook(SRC_XLSX, read_only=True, data_only=True)
    lines = [
        "-- datafront schema ods 贴源表（V2）",
        "-- 由 docs/生成ods库表migration.py 从《YWJG数据对接接口规范.xlsx》V1.1 自动生成",
        "-- 规范更新后：重跑脚本再生成，走 data-front migration 纪律执行",
        "-- 分区策略：ods_fee_detail/ods_lab_report/ods_mr_doc 计划按年 RANGE 分区，",
        "--   当前数据量未达阈值暂建普通表，扩容时走 expand migration（约定 2.3）",
        "",
    ]
    seen: set[str] = set()
    missing = []
    for sheet, (table, uniq, group) in TABLE_MAP.items():
        if sheet not in wb.sheetnames:
            missing.append(f"sheet 缺失: {sheet}")
            continue
        fields = read_sheet(wb[sheet])
        if not fields:
            missing.append(f"字段为空: {sheet}")
            continue
        # 同名列去重（已知勘误：CMS_V_BRXX 中"重度/中度"两列源字段同为 zd）
        seen_cols: dict[str, int] = {}
        deduped: list[tuple[str, str]] = []
        for name, t in fields:
            col = name.lower()
            if col in seen_cols:
                seen_cols[col] += 1
                dup = f"{col}_{seen_cols[col] + 1}"
                print(f"  [去重] {table}: {col} 重复 → {dup}")
                col = dup
            else:
                seen_cols[col] = 1
            deduped.append((col, t))
        fields = deduped
        cols = {f.lower() for f, _ in fields}
        for key in (uniq or []) + (group or []):
            if key.lower() not in cols:
                missing.append(f"{sheet}: 键字段 {key} 不存在（现有: {sorted(cols)[:8]}...）")
        body = [f"  {c} {t}," for c, t in TECH_COLS]
        body += [f"  {name.lower()} {norm_type(t)}," for name, t in fields]
        if uniq:
            body.append(f"  UNIQUE (org_id, {', '.join(uniq)})")
        lines.append(f"-- {sheet} → {table}（{len(fields)} 业务字段）")
        lines.append(f"CREATE TABLE IF NOT EXISTS datafront.{table} (")
        lines.append("\n".join(body).rstrip(","))
        lines.append(");")
        idx_cols = ", ".join(group) if group else (", ".join(uniq) if uniq else "org_id")
        lines.append(
            f"CREATE INDEX IF NOT EXISTS idx_{table}_key ON datafront.{table} (org_id, {idx_cols});"
        )
        lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table}_batch ON datafront.{table} (sync_batch_id);")
        lines.append("")
        seen.add(table)
    wb.close()
    if missing:
        raise SystemExit("校验失败:\n  " + "\n  ".join(missing))
    if len(seen) != 23:
        raise SystemExit(f"表数量异常: {len(seen)}/23")
    return "\n".join(lines)


def inspect() -> None:
    wb = openpyxl.load_workbook(SRC_XLSX, read_only=True, data_only=True)
    for sheet in TABLE_MAP:
        fields = read_sheet(wb[sheet]) if sheet in wb.sheetnames else []
        print(f"== {sheet} ({len(fields)}) ==")
        print("  " + ", ".join(f for f, _ in fields))
    wb.close()


if __name__ == "__main__":
    if "--inspect" in sys.argv:
        inspect()
    else:
        OUT_SQL.parent.mkdir(parents=True, exist_ok=True)
        OUT_SQL.write_text(build_ddl(), encoding="utf-8")
        print(f"OK: {OUT_SQL}")
