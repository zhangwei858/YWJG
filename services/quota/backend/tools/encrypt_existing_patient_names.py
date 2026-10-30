"""一次性数据迁移脚本：存量患者姓名明文 → AES-256-GCM 密文（P0-D 配套）。

背景：
    V4 迁移已将 t_quota_rec_qc / t_quota_home_qc.patient_name 扩列至 VARCHAR(255)，
    服务端写入已统一走 get_aes().encrypt()。本脚本把迁移前落库的存量明文行
    加密回写，使「密文存储 + 出口脱敏」口径完整闭环。

幂等性：
    以「能否被当前 ENCRYPTION_KEY 成功 GCM 解密」判断该行是否已加密——
    能解密（密文行）跳过；解密失败（明文行/脏数据）加密回写。
    可安全重复执行；重复执行时第二次全部跳过。

运行说明（动态测试阶段执行，服务停机窗口内运行以保证一致性）：
    cd services/quota/backend
    # 1) 确认 env.conf / DB_DEFAULTS_FILE 指向目标环境（与服务进程同配置源）
    # 2) 确认 V4 迁移已应用（服务启动一次即可）
    # 3) 执行：
    services/.venv/bin/python -m tools.encrypt_existing_patient_names
    #    或：
    services/.venv/bin/python tools/encrypt_existing_patient_names.py
    # 4) 核对输出统计：plain→encrypted 应等于首次执行时的明文行数，second run 全 skip

回滚策略：
    加密不可逆恢复明文（需同一密钥解密回写）；执行前建议备份两表：
    CREATE TABLE quota.t_quota_rec_qc_bak_YYYYMMDD AS SELECT * FROM quota.t_quota_rec_qc;
"""
from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

# 允许 python tools/encrypt_existing_patient_names.py 直跑
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from config import get_settings  # noqa: E402  # shim 导入即完成 init_settings
from core.security import get_aes  # noqa: E402
from database import db  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("encrypt_patient_names")

# (表名, 主键列)——patient_name 加密涉及的两张 quota 业务表
_TARGETS: list[tuple[str, str]] = [
    ("t_quota_rec_qc", "id"),
    ("t_quota_home_qc", "id"),
]


def _is_encrypted(value: str) -> bool:
    """判断字段值是否已是当前密钥可解的 AES-GCM 密文。"""
    try:
        get_aes().decrypt(value)
        return True
    except Exception:
        return False


async def migrate_table(table: str, pk: str) -> dict[str, int]:
    """单表迁移：读明文行 → 加密回写。返回统计计数。"""
    rows = await db.fetch(
        f"SELECT `{pk}` AS pk, patient_name FROM `{table}` "
        f"WHERE patient_name IS NOT NULL AND patient_name <> ''"
    )
    aes = get_aes()
    encrypted = skipped = cleared = 0
    for row in rows:
        value = str(row["patient_name"])
        if _is_encrypted(value):
            skipped += 1
            continue
        cipher = aes.encrypt(value)
        await db.execute(
            f"UPDATE `{table}` SET patient_name = $1 WHERE `{pk}` = $2",
            cipher, row["pk"],
        )
        encrypted += 1
    # 空串/纯空白明文行置 NULL，避免残留可读片段（密文行不受影响）
    await db.execute(
        f"UPDATE `{table}` SET patient_name = NULL "
        f"WHERE patient_name IS NOT NULL AND TRIM(patient_name) = ''"
    )
    cleared = int(await db.fetchval(
        f"SELECT COUNT(*) FROM `{table}` WHERE patient_name IS NULL"
    ) or 0)
    logger.info("[%s] 明文加密 %s 行，已加密跳过 %s 行（现空值 %s 行）",
                table, encrypted, skipped, cleared)
    return {"encrypted": encrypted, "skipped": skipped}


async def main() -> None:
    """脚本入口：初始化配置与连接池，逐表迁移，输出汇总。"""
    settings = get_settings()
    if settings.app_env == "production":
        # 生产环境显式确认，防误跑：需设置 ENCRYPT_PATIENT_NAMES_CONFIRM=1
        import os
        if os.getenv("ENCRYPT_PATIENT_NAMES_CONFIRM") != "1":
            logger.error("当前为 production 环境：如确认执行，请设置环境变量 "
                         "ENCRYPT_PATIENT_NAMES_CONFIRM=1 后重跑")
            sys.exit(2)
    await db.connect()
    try:
        total: dict[str, int] = {"encrypted": 0, "skipped": 0}
        for table, pk in _TARGETS:
            stat = await migrate_table(table, pk)
            total["encrypted"] += stat["encrypted"]
            total["skipped"] += stat["skipped"]
        logger.info("=== 迁移完成：加密 %s 行，跳过（已加密）%s 行 ===",
                    total["encrypted"], total["skipped"])
    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
