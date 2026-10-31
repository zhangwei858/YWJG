"""字典管理相关原生 SQL（S7 收敛自 services/dict_service.py）。

UACA-005/023：dict_item 的 UNIQUE(dict_code, dict_value) 不含 is_deleted，
查重与库约束同口径（含软删除行、不按 is_deleted 过滤）；
软删语义、IntegrityError 冲突提示逻辑留在 service 层。
"""
from __future__ import annotations

DICT_CODE_LIST = """
        SELECT DISTINCT dict_code, COUNT(*) AS item_count
        FROM dict_item
        WHERE is_deleted = 0
        GROUP BY dict_code
        ORDER BY dict_code
        """

DICT_ITEM_LIST = """
        SELECT id, dict_code, dict_value, dict_label, parent_code,
               sort_order, is_active, remark, created_at, updated_at
        FROM dict_item
        WHERE dict_code = $1 AND is_deleted = 0
        ORDER BY sort_order, id
        """

# UACA-005：查重含软删除行（查重与库唯一键同口径，避免撞 1062 冒成 500）
DICT_ITEM_EXISTS = "SELECT id, is_deleted FROM dict_item WHERE dict_code = $1 AND dict_value = $2"

DICT_ITEM_INSERT = """
            INSERT INTO dict_item (dict_code, dict_value, dict_label, parent_code, sort_order, remark)
            VALUES ($1, $2, $3, $4, $5, $6)
            """

DICT_ITEM_BRIEF_BY_ID = "SELECT id, dict_code, dict_value, dict_label FROM dict_item WHERE id = $1"

DICT_ITEM_BY_ID = "SELECT id, dict_code, dict_value FROM dict_item WHERE id = $1 AND is_deleted = 0"

# UACA-023：dict_value 组内唯一（含软删除行）
DICT_VALUE_DUP = ("SELECT id, is_deleted FROM dict_item "
                  "WHERE dict_code = $1 AND dict_value = $2 AND id != $3")

DICT_ITEM_UPDATE = """
            UPDATE dict_item
            SET dict_label = COALESCE($1, dict_label),
                dict_value = COALESCE($2, dict_value),
                parent_code = COALESCE($3, parent_code),
                sort_order = COALESCE($4, sort_order),
                remark = COALESCE($5, remark),
                is_active = COALESCE($6, is_active),
                updated_at = NOW()
            WHERE id = $7 AND is_deleted = 0
            """

DICT_ITEM_EXISTS_BY_ID = "SELECT id FROM dict_item WHERE id = $1 AND is_deleted = 0"

# dict_item 没有 updated_by 列：操作人由审计上下文 @app_user_id 记录
DICT_ITEM_SOFT_DELETE = "UPDATE dict_item SET is_deleted = 1, updated_at = NOW() WHERE id = $1"
