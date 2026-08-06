"""教育经历 SQL（与 physicians.py 中的 EDUCATION_* 重复，这里聚合便于引用）。"""
from __future__ import annotations

from .physicians import (
    EDUCATION_GET,
    EDUCATION_INSERT,
    EDUCATION_LIST_BY_PHYSICIAN,
    EDUCATION_SOFT_DELETE,
    EDUCATION_UPDATE,
)

__all__ = [
    "EDUCATION_LIST_BY_PHYSICIAN",
    "EDUCATION_GET",
    "EDUCATION_INSERT",
    "EDUCATION_UPDATE",
    "EDUCATION_SOFT_DELETE",
]
