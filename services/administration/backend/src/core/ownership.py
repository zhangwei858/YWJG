"""按 ID 单条操作的归属校验工具（机构隔离闭环 P1-1D / 并发审批 P1-5）。

统一口径（与 V4 已修复模块的列表过滤一致）：
- 记录 org_id 与操作员 org_id 均非空且不相等 → 视为跨机构，403；
- 任一方为 NULL（历史数据 / 平台管理员）→ 放行，由 UPDATE 的
  `AND (org_id = $n OR org_id IS NULL)` SQL 守卫做最终裁决。
"""
from __future__ import annotations

from typing import Any, Optional

from .exceptions import ConflictError, NotFoundError, PermissionError_


def _org_mismatch(row: Optional[dict[str, Any]], operator_org_id: Optional[int]) -> bool:
    """判定行归属与操作员机构是否冲突。"""
    if row is None or operator_org_id is None:
        return False
    org_id = row.get("org_id")
    return org_id is not None and org_id != operator_org_id


def ensure_accessible(row: Optional[dict[str, Any]], entity: str,
                      operator_org_id: Optional[int]) -> None:
    """按 ID 读取/操作前置校验：不存在 → 404，跨机构 → 403。

    row 须为按 id（不带 org 条件）查出的行，且 SELECT 中包含 org_id 列。
    """
    if row is None:
        raise NotFoundError(f"{entity}不存在")
    if _org_mismatch(row, operator_org_id):
        raise PermissionError_(f"无权访问其他机构的{entity}")


def raise_on_zero_update(row: Optional[dict[str, Any]], entity: str,
                         operator_org_id: Optional[int]) -> None:
    """UPDATE/DELETE 影响 0 行时区分"不存在 / 无权操作 / 并发状态变更"。

    row 为按 id 重查（不带 org/is_deleted 条件）的最新行，需含 org_id 列；
    本函数只负责抛异常，不返回：
    - 行已消失 → 404 NotFoundError；
    - org 不匹配 → 403 PermissionError_；
    - 其余（前置状态被并发修改等）→ 409 ConflictError。
    """
    if row is None:
        raise NotFoundError(f"{entity}不存在")
    if _org_mismatch(row, operator_org_id):
        raise PermissionError_(f"无权操作其他机构的{entity}")
    raise ConflictError("状态已变更，请刷新后重试")
