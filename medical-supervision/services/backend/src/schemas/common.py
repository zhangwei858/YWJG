"""通用 Schema：分页、统一响应。"""
from __future__ import annotations

from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageParams(BaseModel):
    """分页参数。"""

    page: int = Field(1, ge=1, description="页码，从 1 开始")
    page_size: int = Field(20, ge=1, le=100, description="每页数量，最大 100")


class PageResult(BaseModel, Generic[T]):
    """分页结果。"""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


def paginate(items: list, total: int, page: int, page_size: int) -> dict[str, Any]:
    """构造分页响应字典。"""
    total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }
