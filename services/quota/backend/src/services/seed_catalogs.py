"""资料库数据导入：手术目录 + CN-DRG分组方案。

读取 资料库/ 下的 Excel 文件，幂等写入 drg schema。
新环境部署时在 main.py 的 _seed_if_needed 中调用。
"""
from __future__ import annotations

import logging
from pathlib import Path

import asyncpg
import openpyxl

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent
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


async def _get_conn() -> asyncpg.Connection:
    from ywjg_common.config import get_settings
    settings = get_settings()
    return await asyncpg.connect(
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
    )


async def create_cn_drg_schema(conn: asyncpg.Connection) -> None:
    """创建 CN-DRG 分组方案明细表 + 序列（幂等）。"""
    seq_defs = {
        "t_drg_cn_mdc": ("cn_mdc_id_seq", "BIGINT"),
        "t_drg_cn_adrg": ("cn_adrg_id_seq", "BIGINT"),
        "t_drg_cn_drg": ("cn_drg_seq", "BIGINT"),
        "t_drg_cn_drg_weight": ("cn_drg_weight_seq", "BIGINT"),
        "t_drg_cn_cc": ("cn_cc_id_seq", "BIGINT"),
        "t_drg_cn_mcc": ("cn_mcc_id_seq", "BIGINT"),
        "t_drg_cn_adrg_dx_detail": ("cn_adrg_dx_seq", "BIGINT"),
        "t_drg_cn_adrg_surg_detail": ("cn_adrg_surg_seq", "BIGINT"),
        "t_drg_cn_mdc_dx_detail": ("cn_mdc_dx_seq", "BIGINT"),
    }

    table_defs: dict[str, str] = {
        "t_drg_cn_mdc": """
            id              BIGINT NOT NULL DEFAULT nextval('drg.cn_mdc_id_seq'),
            mdc_code        VARCHAR(8) NOT NULL,
            mdc_letter      VARCHAR(2),
            mdc_name        VARCHAR(128) NOT NULL,
            adrg_count      INTEGER,
            drg_count       INTEGER,
            surgical_group  INTEGER,
            non_surgical_group INTEGER,
            medical_group   INTEGER,
            mcc_count       INTEGER,
            cc_count        INTEGER,
            no_cc_mcc_count INTEGER,
            no_subdivide_count INTEGER,
            min_weight      NUMERIC,
            max_weight      NUMERIC,
            avg_weight      NUMERIC,
            low_risk_count  INTEGER,
            manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            is_deleted      SMALLINT NOT NULL DEFAULT 0,
            PRIMARY KEY (id),
            CONSTRAINT cn_mdc_mdc_code_key UNIQUE (mdc_code)
        """,
        "t_drg_cn_adrg": """
            id              BIGINT NOT NULL DEFAULT nextval('drg.cn_adrg_id_seq'),
            adrg_code       VARCHAR(8) NOT NULL,
            adrg_name       VARCHAR(256),
            mdc_code        VARCHAR(8) NOT NULL,
            mdc_name        VARCHAR(128) NOT NULL,
            adrg_type       VARCHAR(16),
            cc_mcc_rule     VARCHAR(32),
            drg_count       INTEGER,
            contained_drg_codes TEXT,
            min_weight      NUMERIC,
            max_weight      NUMERIC,
            low_risk_count  INTEGER,
            manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            is_deleted      SMALLINT NOT NULL DEFAULT 0,
            PRIMARY KEY (id),
            CONSTRAINT cn_adrg_adrg_code_key UNIQUE (adrg_code)
        """,
        "t_drg_cn_drg": """
            id              BIGINT NOT NULL DEFAULT nextval('drg.cn_drg_seq'),
            seq             INTEGER,
            drg_code        VARCHAR(8) NOT NULL,
            drg_name        VARCHAR(512) NOT NULL,
            mdc_code        VARCHAR(8) NOT NULL,
            mdc_name        VARCHAR(128) NOT NULL,
            adrg_code       VARCHAR(8) NOT NULL,
            adrg_name       VARCHAR(256),
            adrg_type       VARCHAR(16),
            suffix_code     VARCHAR(4),
            cc_mcc_type     VARCHAR(32),
            weight_rw       NUMERIC,
            is_low_risk     SMALLINT,
            manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            is_deleted      SMALLINT NOT NULL DEFAULT 0,
            PRIMARY KEY (id),
            CONSTRAINT cn_drg_drg_code_key UNIQUE (drg_code)
        """,
        "t_drg_cn_drg_weight": """
            id              BIGINT NOT NULL DEFAULT nextval('drg.cn_drg_weight_seq'),
            seq             INTEGER,
            drg_code        VARCHAR(8) NOT NULL,
            drg_name        VARCHAR(512) NOT NULL,
            mdc_code        VARCHAR(8) NOT NULL,
            adrg_code       VARCHAR(8) NOT NULL,
            adrg_type       VARCHAR(16),
            cc_mcc_type     VARCHAR(32),
            weight_rw       NUMERIC,
            percentile_rank VARCHAR(32),
            manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            is_deleted      SMALLINT NOT NULL DEFAULT 0,
            PRIMARY KEY (id),
            CONSTRAINT cn_drg_weight_drg_code_key UNIQUE (drg_code)
        """,
        "t_drg_cn_cc": """
            id              BIGINT NOT NULL DEFAULT nextval('drg.cn_cc_id_seq'),
            seq             INTEGER,
            dx_code         VARCHAR(32) NOT NULL,
            dx_name         VARCHAR(256) NOT NULL,
            exclusion_table INTEGER,
            manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            is_deleted      SMALLINT NOT NULL DEFAULT 0,
            PRIMARY KEY (id),
            CONSTRAINT cn_cc_dx_code_key UNIQUE (dx_code)
        """,
        "t_drg_cn_mcc": """
            id              BIGINT NOT NULL DEFAULT nextval('drg.cn_mcc_id_seq'),
            seq             INTEGER,
            dx_code         VARCHAR(32) NOT NULL,
            dx_name         VARCHAR(256) NOT NULL,
            exclusion_table INTEGER,
            manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            is_deleted      SMALLINT NOT NULL DEFAULT 0,
            PRIMARY KEY (id),
            CONSTRAINT cn_mcc_dx_code_key UNIQUE (dx_code)
        """,
        "t_drg_cn_adrg_dx_detail": """
            id              BIGINT NOT NULL DEFAULT nextval('drg.cn_adrg_dx_seq'),
            mdc_code        VARCHAR(8) NOT NULL,
            adrg_code       VARCHAR(8) NOT NULL,
            adrg_name       VARCHAR(256),
            path            VARCHAR(16),
            condition_type  VARCHAR(32),
            condition_desc  VARCHAR(256),
            source_table    VARCHAR(32),
            seq             INTEGER,
            dx_code         VARCHAR(32) NOT NULL,
            dx_name         VARCHAR(256) NOT NULL,
            manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            is_deleted      SMALLINT NOT NULL DEFAULT 0,
            PRIMARY KEY (id),
            CONSTRAINT cn_adrg_dx_unique UNIQUE (adrg_code, dx_code, manual_version)
        """,
        "t_drg_cn_adrg_surg_detail": """
            id              BIGINT NOT NULL DEFAULT nextval('drg.cn_adrg_surg_seq'),
            mdc_code        VARCHAR(8) NOT NULL,
            adrg_code       VARCHAR(8) NOT NULL,
            adrg_name       VARCHAR(256),
            path            VARCHAR(16),
            condition_type  VARCHAR(32),
            condition_desc  VARCHAR(256),
            source_table    VARCHAR(32),
            seq             INTEGER,
            surg_code       VARCHAR(32) NOT NULL,
            surg_name       VARCHAR(256) NOT NULL,
            is_operating_room SMALLINT,
            manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            is_deleted      SMALLINT NOT NULL DEFAULT 0,
            PRIMARY KEY (id),
            CONSTRAINT cn_adrg_surg_unique UNIQUE (adrg_code, surg_code, manual_version)
        """,
        "t_drg_cn_mdc_dx_detail": """
            id              BIGINT NOT NULL DEFAULT nextval('drg.cn_mdc_dx_seq'),
            mdc_code        VARCHAR(8) NOT NULL,
            mdc_name        VARCHAR(128) NOT NULL,
            trauma_zone     VARCHAR(64),
            seq             INTEGER,
            dx_code         VARCHAR(32) NOT NULL,
            dx_name         VARCHAR(256) NOT NULL,
            manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            is_deleted      SMALLINT NOT NULL DEFAULT 0,
            PRIMARY KEY (id),
            CONSTRAINT cn_mdc_dx_unique UNIQUE (mdc_code, dx_code, manual_version)
        """,
    }

    # 先创建所有序列（表会引用它们）
    for table_name, (seq_name, seq_type) in seq_defs.items():
        await conn.execute(f"CREATE SEQUENCE IF NOT EXISTS drg.{seq_name}")

    # 再创建所有表
    for table_name, cols_sql in table_defs.items():
        await conn.execute(f"""
            CREATE TABLE IF NOT EXISTS drg.{table_name} ({cols_sql})
        """)

    logger.info("[seed] CN-DRG 分组方案表结构就绪")


async def seed_surgery_catalog(conn: asyncpg.Connection) -> dict[str, int]:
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
            INSERT INTO drg.t_drg_surgery_catalog
                (catalog_type, procedure_code, procedure_name, category, level,
                 is_minimally_invasive, source_version, manual_version, is_active)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 1)
            ON CONFLICT (catalog_type, procedure_code) DO UPDATE SET
                procedure_name = EXCLUDED.procedure_name,
                category = EXCLUDED.category,
                level = EXCLUDED.level,
                is_minimally_invasive = EXCLUDED.is_minimally_invasive,
                source_version = EXCLUDED.source_version,
                manual_version = EXCLUDED.manual_version,
                is_active = EXCLUDED.is_active,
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

            await conn.execute(sql,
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
        actual = await conn.fetchval(
            "SELECT COUNT(*) FROM drg.t_drg_surgery_catalog WHERE catalog_type=$1 AND is_deleted=0",
            cfg["catalog_type"],
        )
        results[cfg["catalog_type"]] = actual
        logger.info("[seed] 手术目录 [%s]: 处理%d行, DB现有%d条",
                     cfg["catalog_type"], inserted, actual)

    return results


async def seed_cn_drg(conn: asyncpg.Connection) -> dict[str, int]:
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
            # 补齐或截断到cols数量
            if len(row) < len(cfg["cols"]):
                row = list(row) + [None] * (len(cfg["cols"]) - len(row))
            rows_data.append(tuple(row[:len(cfg["cols"])]))

        if not rows_data:
            results[cfg["table"]] = 0
            continue

        col_names = cfg["cols"]
        placeholders = ", ".join(f"${j+1}" for j in range(len(col_names)))
        col_defs = ", ".join(col_names)
        unique_col = cfg["unique"]

        # 构建UPSERT语句：明细表用DO NOTHING（manual_version固定'2024'，无需更新）
        if "(" in unique_col:
            conflict_cols = unique_col.replace("(", "").replace(")", "").strip()
            # 复合唯一键表加上manual_version确保约束匹配
            if "manual_version" not in conflict_cols:
                conflict_cols = conflict_cols + ", manual_version"
            sql = f"""
                INSERT INTO drg.{cfg['table']} ({col_defs}, manual_version)
                VALUES ({placeholders}, '2024')
                ON CONFLICT ({conflict_cols}) DO NOTHING
            """
        else:
            sql = f"""
                INSERT INTO drg.{cfg['table']} ({col_defs}, manual_version)
                VALUES ({placeholders}, '2024')
                ON CONFLICT ({unique_col}) DO NOTHING
            """

        # 整数列名称集合（Excel读出来是str或int，需统一转int）
        int_cols = set()
        for cfg_item in CN_DRG_CFG:
            if cfg_item["table"] == cfg["table"]:
                # 根据表名推断整数字段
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
            """将整数字段的值转为int，None保持None；字符串转布尔标记也在此处理"""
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
                    # Excel中"是"/None → 1/NULL
                    result.append(1 if val.strip() == "是" else None)
                else:
                    result.append(val)
            return tuple(result)

        rows_data = [_coerce(r) for r in rows_data]

        batch_size = 1000
        total = 0
        for batch_start in range(0, len(rows_data), batch_size):
            batch = rows_data[batch_start:batch_start + batch_size]
            for row in batch:
                try:
                    await conn.execute(sql, *row)
                    total += 1
                except Exception as e:
                    logger.debug("[seed] %s insert error: %s", cfg["table"], e)

        results[cfg["table"]] = total
        logger.info("[seed] %s: 写入%d条", cfg["table"], total)

    wb.close()
    return results


async def seed_all() -> dict[str, dict[str, int]]:
    """入口：依次执行所有导入，返回各阶段结果。"""
    conn = await _get_conn()
    try:
        logger.info("[seed] 开始导入资料库基准数据...")

        await create_cn_drg_schema(conn)
        surgery_results = await seed_surgery_catalog(conn)
        cn_drg_results = await seed_cn_drg(conn)

        logger.info("[seed] 完成: 手术目录=%s, CN-DRG=%s",
                     surgery_results, cn_drg_results)
        return {"surgery": surgery_results, "cn_drg": cn_drg_results}
    finally:
        await conn.close()


if __name__ == "__main__":
    import asyncio

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    asyncio.run(seed_all())
