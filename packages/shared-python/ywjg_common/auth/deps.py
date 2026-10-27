"""共享认证依赖注入容器。

auth_service / user_service / audit_service 原实现直接 import 服务本地的
db / redis_client / 异常类 / get_settings；收敛进共享包后改由各服务 shim
在模块导入时调用 configure() 注入，行为与原相对导入完全等价（shim 转发的
就是同一批单例/类对象）。

- configure() 为幂等字典合并：多个 shim 重复调用无副作用。
- dep() 在调用点取依赖，故 configure() 只需先于任何 login/list 调用执行。
"""
from __future__ import annotations

from typing import Any, Callable, Optional

# 服务局部依赖：db / redis / auth_error / perm_error / settings_getter / not_found_error / user_out_model
_DEPS: dict[str, Any] = {}


def configure(
    *,
    db: Any = None,
    redis: Any = None,
    auth_error: Any = None,
    perm_error: Any = None,
    settings_getter: Optional[Callable[[], Any]] = None,
    not_found_error: Any = None,
    user_out_model: Any = None,
) -> None:
    """注入服务局部依赖（仅写入本次显式传入的键，可增量调用）。"""
    if db is not None:
        _DEPS["db"] = db
    if redis is not None:
        _DEPS["redis"] = redis
    if auth_error is not None:
        _DEPS["auth_error"] = auth_error
    if perm_error is not None:
        _DEPS["perm_error"] = perm_error
    if settings_getter is not None:
        _DEPS["settings_getter"] = settings_getter
    if not_found_error is not None:
        _DEPS["not_found_error"] = not_found_error
    if user_out_model is not None:
        _DEPS["user_out_model"] = user_out_model


def dep(name: str) -> Any:
    """取已注入依赖；未注入即报错（提示服务 shim 忘记 configure）。"""
    try:
        return _DEPS[name]
    except KeyError:
        raise RuntimeError(
            f"ywjg_common.auth 依赖 '{name}' 未注入：请先在服务 shim 模块导入时调用 configure()"
        ) from None
