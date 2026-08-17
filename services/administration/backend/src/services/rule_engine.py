"""规则引擎：加载、匹配、执行业务规则。

设计稿第2轮 - 第3.2节。
规则以 JSON 存储在 t_admin_rule_def 表，热更新（每次从DB加载），
REJECT 规则命中后短路，可追溯（记录日志）。
"""
from __future__ import annotations

import json
import logging
from typing import Any, Optional

from ..database import db

logger = logging.getLogger(__name__)


class RuleResult:
    """规则执行结果。"""

    def __init__(self, passed: bool, message: str = "", hits: list[dict] | None = None):
        self.passed = passed
        self.message = message
        self.hits = hits or []

    @property
    def is_reject(self) -> bool:
        return not self.passed


async def evaluate_rule_group(
    rule_group: str,
    context: dict[str, Any],
) -> RuleResult:
    """执行规则组评估。

    Args:
        rule_group: 规则组名（如 credential.apply）
        context: 上下文字典（physician_id, credential_type, title_code 等）
    Returns:
        RuleResult: passed=True 放行, passed=False 拦截
    """
    # 1. 加载活跃规则（按优先级降序）
    rules = await db.fetch(
        """
        SELECT rule_id, rule_name, rule_config, priority
        FROM t_admin_rule_def
        WHERE rule_group = $1 AND status = 1 AND is_deleted = 0
          AND (effective_date IS NULL OR effective_date <= CURRENT_DATE)
          AND (expiry_date IS NULL OR expiry_date >= CURRENT_DATE)
        ORDER BY priority DESC
        """,
        rule_group,
    )

    if not rules:
        return RuleResult(passed=True)  # 无规则则放行

    hits: list[dict] = []
    for rule_row in rules:
        # rule_config 是 JSONB，asyncpg 自动解析为 dict
        config = rule_row["rule_config"]
        if isinstance(config, str):
            config = json.loads(config)

        result = _evaluate_rule(config, context)
        if result:
            hits.append({
                "rule_id": rule_row["rule_id"],
                "rule_name": rule_row["rule_name"],
                "action": result["action"],
                "message": result["message"],
            })
            # REJECT 类型立即短路
            if result["action"] == "REJECT":
                logger.warning(
                    "规则拦截: rule=%s physician=%s message=%s",
                    rule_row["rule_id"], context.get("physician_id"), result["message"],
                )
                return RuleResult(passed=False, message=result["message"], hits=hits)

    # 无 REJECT 命中，放行（WARN 仅记录，不拦截）
    return RuleResult(passed=True, hits=hits)


def _evaluate_rule(rule_config: dict, context: dict) -> Optional[dict]:
    """评估单条规则配置，返回动作或 None（未命中）。

    所有条件需同时满足（AND 逻辑）才命中规则。
    空条件列表（如 R-CRE-004）视为不命中，由 service 层单独处理。
    """
    conditions = rule_config.get("conditions", [])
    actions = rule_config.get("actions", [])
    if not conditions or not actions:
        return None  # 无条件的规则不在此处理，由 service 层实现

    # 所有条件组需同时满足（AND逻辑）
    for cond in conditions:
        field = cond.get("field", "")
        operator = cond.get("operator", "EQ")
        value = cond.get("value")

        field_value = _get_nested_field(context, field)
        if not _match(field_value, operator, value):
            return None  # 条件不满足，此规则不命中

    # 所有条件满足，返回第一个动作
    action = actions[0]
    return {
        "action": action.get("type", "WARN"),
        "message": action.get("message", ""),
    }


def _get_nested_field(data: dict, path: str) -> Any:
    """从嵌套字典中获取字段值（支持 t_admin_physician.title_code 路径）。"""
    keys = path.split(".")
    current = data
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
        if current is None:
            return None
    return current


def _match(field_value: Any, operator: str, rule_value: Any) -> bool:
    """条件匹配。"""
    if operator == "EQ":
        return field_value == rule_value
    elif operator == "NE":
        return field_value != rule_value
    elif operator == "IN":
        return field_value in rule_value if isinstance(rule_value, list) else False
    elif operator == "NOT_IN":
        return field_value not in rule_value if isinstance(rule_value, list) else True
    elif operator == "GT":
        return (field_value or 0) > (rule_value or 0)
    elif operator == "LT":
        return (field_value or 0) < (rule_value or 0)
    return False
