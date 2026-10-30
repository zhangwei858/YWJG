# -*- coding: utf-8 -*-
"""测试数据导入工具：测试数据用/ 月度标准数据 xlsx → datafront.ods_ba。

数据链路：xlsx（每月约 6 千行 × 333 标准列）--映射--> ods_ba（HIS 源字段 217 列）
        --(bern-drg 消费任务 drg_case_batch)--> drg.t_drg_mr → 报表。

映射规则（与 data-front 视图映射同源）：
  1. 标准字段小写直接命中 ods_ba 列（如 BAH → bah）；
  2. 经「字段映射说明」sheet 的 源字段（HIS 拼音）命中（如 USERNAME → ddyljgmc）；
  3. 其余为推算/派生字段（费用分项推算、责任护士模拟等），不属于 HIS 接口范围，不导入。

ods_ba 通用列按 datafront 契约填写：org_id=1、source_system='test-xlsx'、
synced_at=导入时刻（消费水位）、update_date=结算时间、uniq_field=流水号、relation_field=病案号。

幂等：导入前 DELETE source_system='test-xlsx' 的旧数据，可安全重放。

用法：
    services/.venv/bin/python tools/import_test_data.py                # 全部 12 个月
    services/.venv/bin/python tools/import_test_data.py --month 2026-09
    services/.venv/bin/python tools/import_test_data.py --dry-run      # 只打印映射与行数
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pymysql

logger = logging.getLogger("import_test_data")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "测试数据用"
SOURCE_SYSTEM = "test-xlsx"
BATCH_SIZE = 500

# ods_ba 通用列（导入侧固定值）
COMMON_COLS: dict[str, object] = {
    "org_id": 1,
    "source_system": SOURCE_SYSTEM,
    "is_revoked": 0,
}


def db_conf() -> dict[str, str]:
    """从仓库根 env.conf 读取数据库连接参数。"""
    conf: dict[str, str] = {}
    for line in (ROOT / "env.conf").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            conf[k.strip()] = v.strip()
    return conf


def load_ods_columns(conn: pymysql.connections.Connection) -> set[str]:
    """ods_ba 实际列集。"""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema='datafront' AND table_name='ods_ba'"
        )
        return {r[0] for r in cur.fetchall()}


def build_column_mapping(ws_data, ws_map, ods_cols: set[str]) -> tuple[dict[str, str], list[str]]:
    """标准字段 → ods_ba 列映射；返回 (映射, 未命中的派生字段清单)。"""
    std_fields = [str(c).strip() for c in next(ws_data.iter_rows(max_row=1, values_only=True)) if c]
    src_of: dict[str, str] = {}
    for row in ws_map.iter_rows(min_row=2, values_only=True):
        if row and row[1]:
            src_of[str(row[1]).strip()] = str(row[3]).strip() if row[3] else ""

    mapping: dict[str, str] = {}
    derived: list[str] = []
    for std in std_fields:
        src = src_of.get(std, "")
        if src.lower() in ods_cols:
            mapping[std] = src.lower()
        elif std.lower() in ods_cols:
            mapping[std] = std.lower()
        else:
            derived.append(std)
    return mapping, derived


def iter_rows(ws_data, mapping: dict[str, str], synced_at: datetime, month: str):
    """逐行产出（列名, 值）元组列表；空串置 None。

    uniq_field 需满足 (org_id, uniq_field) 唯一键：优先流水号 LSH；
    无流水号用 月份-病案号-住院次数；同文件内重复（含 LSH 重复）追加行序号去重，
    行序由文件本身决定，重跑幂等。
    """
    std_fields = [str(c).strip() for c in next(ws_data.iter_rows(max_row=1, values_only=True)) if c]
    seen: set[str] = set()
    seq = 0
    for row in ws_data.iter_rows(min_row=2, values_only=True):
        if row is None or all(v is None or str(v).strip() == "" for v in row):
            continue
        seq += 1
        raw = dict(zip(std_fields, row))
        vals: dict[str, object] = dict(COMMON_COLS)
        vals["synced_at"] = synced_at
        # 水位/关联字段：update_date=结算时间，uniq_field=流水号，relation_field=病案号
        vals["update_date"] = _to_dt(raw.get("JSSJ")) or synced_at
        uniq = _to_str(raw.get("LSH")) or _to_str(raw.get("BAH")) or str(seq)
        uniq = f"{month}-{uniq}-{_to_str(raw.get('ZYCS')) or '0'}"
        if uniq in seen:
            uniq = f"{uniq}-{seq}"
        seen.add(uniq)
        vals["uniq_field"] = uniq
        # relation_field 有 (org_id, relation_field) 唯一键：病案号跨月会重复（跨月住院），
        # 用「病案号-住院次数」就诊级标识保证唯一（消费侧 MR 映射不读该列，不影响跑批）
        vals["relation_field"] = f"{_to_str(raw.get('BAH')) or seq}-{_to_str(raw.get('ZYCS')) or '0'}"
        for std, col in mapping.items():
            v = raw.get(std)
            if isinstance(v, str):
                v = v.strip()
                if v == "":
                    v = None
            vals[col] = v
        # 日期列对齐下游契约：medical_record_fact 守卫为 ^YYYY/M/D$（斜杠纯日期），
        # xlsx 标准数据是 ISO 格式，入院/出院时间在此转斜杠
        for col in ("rysj", "cysj"):
            if col in vals and vals[col] is not None:
                vals[col] = _to_slash_date(vals[col])
        yield vals


def _to_slash_date(v: object) -> object:
    """ISO/带时间日期串 → 'YYYY/M/D' 纯日期（下游视图正则契约）。"""
    s = str(v).strip()
    if "/" in s:
        return s
    date_part = s.split(" ")[0]
    y, _, mmd = date_part.partition("-")
    mm, _, d = mmd.partition("-")
    try:
        return f"{int(y)}/{int(mm)}/{int(d)}"
    except ValueError:
        return v


def _to_str(v: object) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _to_dt(v: object) -> datetime | None:
    if isinstance(v, datetime):
        return v
    s = _to_str(v)
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:26] if "%f" in fmt else s, fmt)
        except ValueError:
            continue
    return None


def import_month(conn: pymysql.connections.Connection, xlsx: Path, ods_cols: set[str],
                 dry_run: bool) -> tuple[int, int, int]:
    """导入单个月度文件，返回 (读入行数, 落库行数, 映射列数)。"""
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    try:
        ws_data, ws_map = wb["数据"], wb["字段映射说明"]
        mapping, derived = build_column_mapping(ws_data, ws_map, ods_cols)
        month = xlsx.name.split("_")[0]
        synced_at = datetime.now()

        rows = list(iter_rows(ws_data, mapping, synced_at, month))
        logger.info("%s：标准字段 %d → ods 列 %d（派生不入库 %d），行数 %d",
                    month, len(mapping) + len(derived), len(mapping), len(derived), len(rows))
        if dry_run:
            return len(rows), 0, len(mapping)

        cols = list(next(iter(rows)).keys()) if rows else []
        if not cols:
            return 0, 0, len(mapping)
        quoted = ", ".join(f"`{c}`" for c in cols)
        ph = ", ".join(["%s"] * len(cols))
        # 与 data-front 同步器同语义：同就诊多版本（撤回重传）后写覆盖
        upsert = ", ".join(f"`{c}`=VALUES(`{c}`)" for c in cols if c not in ("org_id", "relation_field"))
        sql = (f"INSERT INTO `datafront`.`ods_ba` ({quoted}) VALUES ({ph}) "
               f"ON DUPLICATE KEY UPDATE {upsert}")

        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM `datafront`.`ods_ba` WHERE source_system=%s AND "
                "update_date >= %s AND update_date < %s + INTERVAL 1 MONTH",
                (SOURCE_SYSTEM, f"{month}-01", f"{month}-01"),
            )
            deleted = cur.rowcount
            for i in range(0, len(rows), BATCH_SIZE):
                chunk = [tuple(r[c] for c in cols) for r in rows[i:i + BATCH_SIZE]]
                cur.executemany(sql, chunk)
            inserted = cur.rowcount
        conn.commit()
        logger.info("%s：清除旧数据 %d 行，写入 %d 行", month, deleted, inserted)
        return len(rows), inserted, len(mapping)
    finally:
        wb.close()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="测试数据 xlsx → datafront.ods_ba 导入")
    parser.add_argument("--month", default=None, help="仅导指定月份，如 2026-09（默认全部）")
    parser.add_argument("--dry-run", action="store_true", help="只评估映射与行数，不写库")
    args = parser.parse_args()

    files = sorted(DATA_DIR.glob("*_标准数据.xlsx"))
    if args.month:
        files = [f for f in files if f.name.startswith(args.month)]
    if not files:
        logger.error("未找到匹配的 xlsx（目录=%s, month=%s）", DATA_DIR, args.month)
        return 1

    conf = db_conf()
    conn = pymysql.connect(
        host=conf.get("DB_HOST", "127.0.0.1"), port=int(conf.get("DB_PORT", "3306")),
        user=conf.get("DB_USER", "med_admin"), password=conf.get("DB_PASSWORD", ""),
        charset="utf8mb4", autocommit=False,
    )
    try:
        ods_cols = load_ods_columns(conn)
        total = 0
        for f in files:
            _, inserted, _ = import_month(conn, f, ods_cols, args.dry_run)
            total += inserted
        logger.info("合计写入 %d 行（%d 个文件）", total, len(files))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
