"""科室字典补种：从病案出院科别反查补齐 drg.t_drg_dept_dict（独立运维脚本）。

t_drg_dept_dict 为空时，报表科室列经
LEFT JOIN drg.t_drg_dept_dict d ON d.dept_code = v.`出院科别`
全部落到 COALESCE 兜底显示"未知科室(A07)"。本脚本从 drg.t_drg_mr 提取
DISTINCT 出院科别（非空），对字典缺失的编码幂等补种：

- dept_code = 出院科别编码
- dept_name = 编码本身（**占位名**：真实科室名称待字典数据源接入后
  UPDATE t_drg_dept_dict 替换，本脚本不做任何名称猜测）
- dept_category = '临床'，is_deleted = 0（org_id：V1 建表无该列，不写）
- 幂等：已存在编码（含软删行，唯一键冲突）跳过，INSERT IGNORE 兜底并发

用法（需 DB_DEFAULTS_FILE 指向 MySQL 客户端口令文件，同 tools/seed_drg_catalogs.py）：
    python tools/seed_dept_dict_from_mr.py
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import aiomysql

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "packages" / "shared-python"))

from ywjg_common.database import connect_kwargs  # noqa: E402
from ywjg_common.sqlbind import bind  # noqa: E402

logger = logging.getLogger(__name__)

# 病案中的出院科别编码（非空、未软删）
MR_DEPT_CODES_SQL = """
    SELECT DISTINCT `出院科别` FROM t_drg_mr
    WHERE `出院科别` IS NOT NULL AND `出院科别` <> '' AND is_deleted = 0
    ORDER BY 1
"""

# 字典已存在的编码（含软删行：唯一键 dept_code 冲突时 INSERT IGNORE 也不生效）
EXISTING_CODES_SQL = "SELECT dept_code FROM t_drg_dept_dict"

# 补种：dept_name 先用编码占位，真实名称待字典数据源接入后统一 UPDATE
INSERT_DEPT_SQL = """
    INSERT IGNORE INTO t_drg_dept_dict
        (dept_code, dept_name, dept_category, source_note, is_deleted)
    VALUES ($1, $1, '临床', '病案出院科别自动补种（占位名，真实名称待字典数据源接入后更新）', 0)
"""


async def _execute(cur: aiomysql.Cursor, sql: str, *args) -> None:
    await cur.execute(bind(sql, args))


async def seed_dept_dict(conn: aiomysql.Connection) -> dict[str, int]:
    """幂等补种科室字典，返回 {mr编码数, 新增数, 字典总数}。"""
    async with conn.cursor() as cur:
        await _execute(cur, MR_DEPT_CODES_SQL)
        mr_codes = [r[0] for r in await cur.fetchall()]

        await _execute(cur, EXISTING_CODES_SQL)
        have = {r[0] for r in await cur.fetchall()}

        pending = [c for c in mr_codes if c not in have]
        for code in pending:
            await _execute(cur, INSERT_DEPT_SQL, code)

        await _execute(cur, "SELECT COUNT(*) FROM t_drg_dept_dict")
        total = (await cur.fetchone())[0]
        await conn.commit()

    logger.info("[seed] t_drg_dept_dict: MR编码%d个, 已存在%d个, 新增%d个, 字典现共%d行",
                len(mr_codes), len(mr_codes) - len(pending), len(pending), total)
    return {"mr_codes": len(mr_codes), "inserted": len(pending), "total": int(total)}


async def seed_all() -> dict[str, int]:
    """入口：补种科室字典并回报计数。"""
    conn = await aiomysql.connect(**connect_kwargs("drg"))
    try:
        logger.info("[seed] 开始补种 drg.t_drg_dept_dict（来源 t_drg_mr 出院科别）...")
        return await seed_dept_dict(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    import asyncio

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    asyncio.run(seed_all())
