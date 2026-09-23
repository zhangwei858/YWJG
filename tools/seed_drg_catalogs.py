"""资料库数据导入：手术目录 + CN-DRG分组方案（独立运维脚本）。

读取 资料库/ 下的 Excel 文件，幂等写入 drg 库（owner = bern-drg，
本脚本以运维身份代 owner 落地目录数据，见《数据库Schema所有权与变更约定.md》2.4 V-3 整改记录）。
原先由 quota 启动 lifespan 自动执行，因跨域写违规于 2026-09-23 迁出为手动脚本。

用法（需 DB_DEFAULTS_FILE 指向 MySQL 客户端口令文件，同 tools/mysql-migration）：
    python tools/seed_drg_catalogs.py
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import aiomysql
import openpyxl

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "packages" / "shared-python"))

from ywjg_common.database import connect_kwargs  # noqa: E402
from ywjg_common.sqlbind import bind  # noqa: E402

logger = logging.getLogger(__name__)

DATA_DIR = REPO_ROOT / "资料库"


# ── 手术目录导入配置 ──────────────────────────────────────────────
SURGERY_CFG = [
    {
        "file": "公立医院绩效监测四级手术目录（2023版）.xlsx",
        "sheet": "2122四级手术目录",
        "catalog_type": "level4",
        "level": 4,
        "code_col": 0,
        "name_col": 1,
        "category_col": 2,
        "flag": "四级手术",
    },
    {
        "file": "公立医院绩效监测三级手术目录（2023版）.xlsx",
        "sheet": "3603条三级手术目录",
        "catalog_type": "level3",
        "level": 3,
        "code_col": 0,
        "name_col": 1,
        "category_col": 2,
        "flag": "三级手术",
    },
    {
        "file": "公立医院绩效监测微创手术目录（2023版）.xlsx",
        "sheet": "微创目录(904条)",
        "catalog_type": "minimally_invasive",
        "level": None,
        "code_col": 2,
        "name_col": 3,
        "category_col": 4,
        "flag_col": 6,
        "flag": "微创手术",
    },
]


# ── CN-DRG分组方案导入配置 ───────────────────────────────────────
CN_DRG_CFG = [
    {
        "sheet": "01_MDC目录",
        "table": "t_drg_cn_mdc",
        "cols": ("mdc_code", "mdc_letter", "mdc_name", "adrg_count", "drg_count",
                 "surgical_group", "non_surgical_group", "medical_group",
                 "mcc_count", "cc_count", "no_cc_mcc_count", "no_subdivide_count",
                 "min_weight", "max_weight", "avg_weight", "low_risk_count"),
        "unique": "mdc_code",
    },
    {
        "sheet": "02_ADRG目录",
        "table": "t_drg_cn_adrg",
        "cols": ("adrg_code", "adrg_name", "mdc_code", "mdc_name", "adrg_type",
                 "cc_mcc_rule", "drg_count", "contained_drg_codes",
                 "min_weight", "max_weight", "low_risk_count"),
        "unique": "adrg_code",
    },
    {
        "sheet": "03_DRG组目录",
        "table": "t_drg_cn_drg",
        "cols": ("seq", "drg_code", "drg_name", "mdc_code", "mdc_name",
                 "adrg_code", "adrg_name", "adrg_type", "suffix_code",
                 "cc_mcc_type", "weight_rw", "is_low_risk"),
        "unique": "drg_code",
    },
    {
        "sheet": "04_权重表",
        "table": "t_drg_cn_drg_weight",
        "cols": ("seq", "drg_code", "drg_name", "mdc_code", "adrg_code",
                 "adrg_type", "cc_mcc_type", "weight_rw", "percentile_rank"),
        "unique": "drg_code",
    },
    {
        "sheet": "05_CC表",
        "table": "t_drg_cn_cc",
        "cols": ("seq", "dx_code", "dx_name", "exclusion_table"),
        "unique": "dx_code",
    },
    {
        "sheet": "06_MCC表",
        "table": "t_drg_cn_mcc",
        "cols": ("seq", "dx_code", "dx_name", "exclusion_table"),
        "unique": "dx_code",
    },
    {
        "sheet": "12_ADRG诊断明细",
        "table": "t_drg_cn_adrg_dx_detail",
        "cols": ("mdc_code", "adrg_code", "adrg_name", "path", "condition_type",
                 "condition_desc", "source_table", "seq", "dx_code", "dx_name"),
        "unique": "(adrg_code, dx_code)",
    },
    {
        "sheet": "13_ADRG手术明细",
        "table": "t_drg_cn_adrg_surg_detail",
        "cols": ("mdc_code", "adrg_code", "adrg_name", "path", "condition_type",
                 "condition_desc", "source_table", "seq", "surg_code", "surg_name",
                 "is_operating_room"),
        "unique": "(adrg_code, surg_code)",
    },
    {
        "sheet": "14_MDC主诊表明细",
        "table": "t_drg_cn_mdc_dx_detail",
        "cols": ("mdc_code", "mdc_name", "trauma_zone", "seq", "dx_code", "dx_name"),
        "unique": "(mdc_code, dx_code)",
    },
]


async def _get_conn() -> aiomysql.Connection:
    return await aiomysql.connect(**connect_kwargs("drg"))


async def _execute(conn: aiomysql.Connection, sql: str, *args) -> None:
    async with conn.cursor() as cur:
        await cur.execute(bind(sql, args))


async def _fetchval(conn: aiomysql.Connection, sql: str, *args):
    async with conn.cursor() as cur:
        await cur.execute(bind(sql, args))
        row = await cur.fetchone()
        return row[0] if row else None


async def _fetchall(conn: aiomysql.Connection, sql: str, *args) -> list[tuple]:
    async with conn.cursor() as cur:
        await cur.execute(bind(sql, args))
        return list(await cur.fetchall())


async def seed_surgery_catalog(conn: aiomysql.Connection) -> dict[str, int]:
    """幂等导入手术级别目录，返回各类型 DB 中的总条数。"""
    results: dict[str, int] = {}

    for cfg in SURGERY_CFG:
        filepath = DATA_DIR / cfg["file"]
        if not filepath.exists():
            logger.warning("[seed] 文件不存在: %s", filepath.name)
            continue

        wb = openpyxl.load_workbook(str(filepath), read_only=True)
        if cfg["sheet"] not in wb.sheetnames:
            logger.warning("[seed] sheet不存在: %s", cfg["sheet"])
            wb.close()
            continue

        ws = wb[cfg["sheet"]]
        inserted = 0
        sql = """
            INSERT INTO t_drg_surgery_catalog
                (catalog_type, procedure_code, procedure_name, category, level,
                 is_minimally_invasive, source_version, manual_version, is_active)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 1)
            ON DUPLICATE KEY UPDATE
                procedure_name = VALUES(procedure_name),
                category = VALUES(category),
                level = VALUES(level),
                is_minimally_invasive = VALUES(is_minimally_invasive),
                source_version = VALUES(source_version),
                manual_version = VALUES(manual_version),
                is_active = VALUES(is_active),
                updated_at = NOW()
        """

        for row in ws.iter_rows(values_only=True):
            code = row[cfg["code_col"]]
            flag_col = cfg.get("flag_col", 4)
            flag = row[flag_col] if flag_col < len(row) else None
            if not code or flag != cfg["flag"]:
                continue

            name = row[cfg["name_col"]] if cfg["name_col"] < len(row) else None
            category = row[cfg["category_col"]] if cfg["category_col"] < len(row) else None

            await _execute(conn, sql,
                cfg["catalog_type"],
                str(code).strip(),
                str(name).strip() if name else "",
                str(category).strip() if category else None,
                cfg["level"],
                1 if cfg["catalog_type"] == "minimally_invasive" else 0,
                "2023版",
                "2025",
            )
            inserted += 1

        wb.close()
        actual = await _fetchval(
            conn,
            "SELECT COUNT(*) FROM t_drg_surgery_catalog WHERE catalog_type=$1 AND is_deleted=0",
            cfg["catalog_type"],
        )
        results[cfg["catalog_type"]] = actual
        logger.info("[seed] 手术目录 [%s]: 处理%d行, DB现有%d条",
                     cfg["catalog_type"], inserted, actual)

    return results


async def seed_cn_drg(conn: aiomysql.Connection) -> dict[str, int]:
    """幂等导入CN-DRG分组方案明细，返回各表插入条数。"""
    filepath = DATA_DIR / "CN-DRG绩效监测版_分组方案目录明细.xlsx"
    if not filepath.exists():
        logger.warning("[seed] CN-DRG文件不存在: %s", filepath.name)
        return {}

    wb = openpyxl.load_workbook(str(filepath), read_only=True)
    results: dict[str, int] = {}

    for cfg in CN_DRG_CFG:
        if cfg["sheet"] not in wb.sheetnames:
            logger.warning("[seed] sheet不存在: %s", cfg["sheet"])
            continue

        ws = wb[cfg["sheet"]]
        headers = None
        rows_data: list[tuple] = []

        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i == 0:
                continue
            if headers is None:
                headers = row
                continue
            if not any(v is not None for v in row):
                continue
            if len(row) < len(cfg["cols"]):
                row = list(row) + [None] * (len(cfg["cols"]) - len(row))
            rows_data.append(tuple(row[:len(cfg["cols"])]))

        if not rows_data:
            results[cfg["table"]] = 0
            continue

        col_names = cfg["cols"]
        placeholders = ", ".join(f"${j+1}" for j in range(len(col_names)))
        col_defs = ", ".join(col_names)

        # 幂等导入：INSERT IGNORE 兜住并发/重复，但真正的去重靠下面的已存在键过滤
        sql = f"""
            INSERT IGNORE INTO `{cfg['table']}` ({col_defs}, manual_version)
            VALUES ({placeholders}, '2024')
        """

        int_cols = set()
        for cfg_item in CN_DRG_CFG:
            if cfg_item["table"] == cfg["table"]:
                int_col_map = {
                    "t_drg_cn_mdc": {"adrg_count", "drg_count", "surgical_group", "non_surgical_group",
                                     "medical_group", "mcc_count", "cc_count", "no_cc_mcc_count",
                                     "no_subdivide_count", "low_risk_count"},
                    "t_drg_cn_adrg": {"drg_count", "low_risk_count"},
                    "t_drg_cn_drg": {"seq", "is_low_risk"},
                    "t_drg_cn_drg_weight": {"seq"},
                    "t_drg_cn_cc": {"seq", "exclusion_table"},
                    "t_drg_cn_mcc": {"seq", "exclusion_table"},
                    "t_drg_cn_adrg_dx_detail": {"seq"},
                    "t_drg_cn_adrg_surg_detail": {"seq"},
                    "t_drg_cn_mdc_dx_detail": {"seq"},
                }
                int_cols = int_col_map.get(cfg["table"], set())
                break

        def _coerce(row: tuple) -> tuple:
            result = []
            for j, val in enumerate(row):
                col = col_names[j]
                if val is None:
                    result.append(None)
                elif col in int_cols:
                    try:
                        result.append(int(val))
                    except (ValueError, TypeError):
                        result.append(None)
                elif col == "is_operating_room" and isinstance(val, str):
                    result.append(1 if val.strip() == "是" else None)
                else:
                    result.append(val)
            return tuple(result)

        rows_data = [_coerce(r) for r in rows_data]

        # 先查库里已有的唯一键，只补缺失行。全量重推的话，MySQL 会对每一行冲突回一条
        # 1062 warning，aiomysql 逐条 SHOW WARNINGS 再抛 Python Warning——几万行明细就是
        # 几分钟启动 + 十几 MB 日志（PG 的 ON CONFLICT DO NOTHING 是静默的，没这个问题）。
        key_cols = [c.strip() for c in cfg["unique"].strip("()").split(",")]
        key_idx = [col_names.index(c) for c in key_cols]
        existing = await _fetchall(
            conn,
            f"SELECT {', '.join(f'`{c}`' for c in key_cols)} FROM `{cfg['table']}`",
        )
        have = {tuple(r) for r in existing}
        pending = [r for r in rows_data
                   if tuple(r[j] for j in key_idx) not in have]

        total = 0
        for row in pending:
            try:
                await _execute(conn, sql, *row)
                total += 1
            except Exception as e:
                logger.debug("[seed] %s insert error: %s", cfg["table"], e)

        results[cfg["table"]] = total
        logger.info("[seed] %s: 目录%d行, 已存在%d行, 新增%d行",
                    cfg["table"], len(rows_data), len(rows_data) - len(pending), total)

    wb.close()
    return results


async def seed_all() -> dict[str, dict[str, int]]:
    """入口：依次执行所有导入，返回各阶段结果。"""
    conn = await _get_conn()
    try:
        logger.info("[seed] 开始导入资料库基准数据...")

        surgery_results = await seed_surgery_catalog(conn)
        cn_drg_results = await seed_cn_drg(conn)

        logger.info("[seed] 完成: 手术目录=%s, CN-DRG=%s",
                     surgery_results, cn_drg_results)
        return {"surgery": surgery_results, "cn_drg": cn_drg_results}
    finally:
        conn.close()


if __name__ == "__main__":
    import asyncio

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    asyncio.run(seed_all())
