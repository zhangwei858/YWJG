"""系统配置相关原生 SQL（S7 收敛自 services/config_service.py）。

KNOWN-VIOLATION 写点：sys_config 直写保持原语句原样（配置变更审计经触发器落库）。
"""
from __future__ import annotations

# 动态条件：category 过滤片段由 service 层拼入 {where}
CONFIG_LIST = """
        SELECT c.id, c.config_key, c.config_value, c.category, c.description,
               c.updated_by, u.real_name AS updater_name, c.updated_at
        FROM sys_config c
        LEFT JOIN sys_user u ON c.updated_by = u.id AND u.is_deleted = 0
        WHERE {where}
        ORDER BY category, config_key
        """

CONFIG_BY_KEY = "SELECT id, config_key FROM sys_config WHERE config_key = $1 AND is_deleted = 0"

CONFIG_VALUE_UPDATE = """
            UPDATE sys_config
            SET config_value = $1, updated_at = NOW(), updated_by = $2
            WHERE config_key = $3 AND is_deleted = 0
            """
