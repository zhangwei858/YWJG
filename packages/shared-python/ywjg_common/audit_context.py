"""请求级审计上下文（共享）：中间件采集 + 审计会话变量权威命名。

链路：
    本模块中间件 → contextvars → database.set_user_context 一次 SET 写满 8 个
    连接级会话变量 → 表触发器 trg_audit_* → public.sp_audit_log → public.audit_log

为什么需要一个权威清单（CM-010 回归根因）：
    cooperation-main 历史上写 @app_ua/@app_user_role，uaca-pre 写 @app_user_agent/@app_role，
    而库里只有一份 sp_audit_log（后应用的覆盖先应用的），只能消费其中一套命名，
    另一套写了也没人读 → user_role/user_agent/request_url/request_method 恒空。
    本模块的 AUDIT_CONTEXT_VARS 是唯一命名口径，各服务不得自定义会话变量名。

安全口径（INFRA-017 收尾）：
    X-Forwarded-For 只在直连对端属于 TRUSTED_PROXY_CIDRS 时才采信，
    否则一律用 socket 对端地址——否则任何人加一个请求头就能伪造审计 IP。
"""
from __future__ import annotations

import contextvars
import ipaddress
import logging
import secrets
from typing import Any, Optional

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from .config import get_settings
from .security import decode_token

logger = logging.getLogger(__name__)

# 会话变量 → audit_log 列宽（超长直接截断，避免触发器写入报 1406）
USER_ID_VAR = "@app_user_id"
USER_NAME_VAR = "@app_user_name"
MODULE_VAR = "@app_module"
ROLE_VAR = "@app_role"
IP_VAR = "@app_ip"
USER_AGENT_VAR = "@app_user_agent"
URL_VAR = "@app_url"
METHOD_VAR = "@app_method"

# 调用方（set_user_context）负责写入的前三项
CALLER_VARS = (USER_ID_VAR, USER_NAME_VAR, MODULE_VAR)
# 请求侧（本模块中间件）负责写入的后五项
REQUEST_VARS = (ROLE_VAR, IP_VAR, USER_AGENT_VAR, URL_VAR, METHOD_VAR)
# 事务/连接归还前必须全部复位的完整清单
AUDIT_CONTEXT_VARS = CALLER_VARS + REQUEST_VARS

_MAX_LEN = {
    USER_NAME_VAR: 64,
    MODULE_VAR: 32,
    ROLE_VAR: 32,
    IP_VAR: 45,
    USER_AGENT_VAR: 256,
    URL_VAR: 256,
    METHOD_VAR: 8,
}

# 随 asyncio 任务传播；写库时由 set_user_context 读取
_request_ctx: contextvars.ContextVar[Optional[dict[str, Optional[str]]]] = contextvars.ContextVar(
    "ywjg_audit_request_ctx", default=None
)

_nets_cache: dict[str, Any] = {"raw": None, "nets": []}

# DF-011/DF-031：一次请求一个关联号。兜底 500 对外只能说"服务器内部错误"
# （CM-022 禁止透传内部异常与 SQL 细节），没有关联号就没有任何一条路径能把用户
# 报障和日志里的那次 traceback 对上。号只由服务端生成，不采信请求头。
TRACE_ID_HEADER = "X-Trace-Id"
_trace_id: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "ywjg_trace_id", default=None
)


def new_trace_id() -> str:
    return secrets.token_hex(8)


def set_trace_id(value: str) -> None:
    _trace_id.set(value)


def current_trace_id() -> Optional[str]:
    """当前请求的关联号；不在请求上下文里（调度器、后台任务）返回 None。"""
    return _trace_id.get()


def _clip(var: str, value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text[:_MAX_LEN[var]] or None


def trusted_proxy_networks() -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    """解析 TRUSTED_PROXY_CIDRS（逗号分隔 CIDR/IP），非法项告警并忽略。

    按原始串缓存：每个请求都要判定一次，配置在进程生命周期内不变。
    """
    raw = get_settings().trusted_proxy_cidrs
    if raw == _nets_cache["raw"]:
        return _nets_cache["nets"]
    nets: list = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            nets.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            logger.warning("TRUSTED_PROXY_CIDRS 含非法网段，已忽略：%r", item)
    _nets_cache.update(raw=raw, nets=nets)
    return nets


def _is_trusted_proxy(addr: str, nets) -> bool:
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    return any(ip in net for net in nets)


def client_ip_of(request: Request) -> Optional[str]:
    """直连对端属受信代理时取 X-Forwarded-For 首段，否则取 socket 对端地址。"""
    peer = request.client.host if request.client else None
    nets = trusted_proxy_networks()
    if peer and nets and _is_trusted_proxy(peer, nets):
        xff = request.headers.get("x-forwarded-for")
        if xff:
            first = xff.split(",")[0].strip()
            if _looks_like_ip(first):
                return _clip(IP_VAR, first)
            logger.warning("X-Forwarded-For 首段非 IP，已忽略：%r", first[:64])
    return _clip(IP_VAR, peer)


def _looks_like_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def role_of(request: Request) -> Optional[str]:
    """从已验签的 Access Token 取 role 声明。

    必须验签后再采信：未验签的 payload 由请求方自定，等于把审计角色列交给攻击者写。
    无 token / 无效 token（登录、公开接口）返回 None，触发器落 NULL。
    """
    authorization = request.headers.get("authorization") or ""
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    try:
        claims = decode_token(token)
    except Exception:
        return None
    return _clip(ROLE_VAR, claims.get("role"))


def capture(request: Request) -> dict[str, Optional[str]]:
    """采集当前请求的审计上下文（请求侧五个变量）。"""
    return {
        ROLE_VAR: role_of(request),
        IP_VAR: client_ip_of(request),
        USER_AGENT_VAR: _clip(USER_AGENT_VAR, request.headers.get("user-agent")),
        URL_VAR: _clip(URL_VAR, str(request.url)),
        METHOD_VAR: _clip(METHOD_VAR, request.method),
    }


def set_request_context(ctx: dict[str, Optional[str]]) -> None:
    _request_ctx.set(dict(ctx))


def current_request_context() -> dict[str, Optional[str]]:
    """当前任务的请求侧审计上下文（不在请求内返回 None 值的空 dict 项）。"""
    ctx = _request_ctx.get()
    if ctx is None:
        return {}
    return dict(ctx)


class AuditContextMiddleware(BaseHTTPMiddleware):
    """把请求上下文存入 contextvars；采集失败绝不影响业务请求。"""

    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        set_trace_id(new_trace_id())
        try:
            set_request_context(capture(request))
        except Exception as exc:  # 审计上下文是旁路能力，不能拖垮请求
            logger.warning("审计上下文采集失败：%s", exc)
        response = await call_next(request)
        # 兜底 500 的关联号要能被用户直接抄给运维；异常处理器已写进 body，
        # 这里统一再挂一份响应头，成功响应也可用它做跨服务日志串联。
        response.headers.setdefault(TRACE_ID_HEADER, current_trace_id() or "")
        return response


def add_audit_middleware(app) -> None:
    """各服务 create_app() 统一调用（替代此前 uaca/cooperation 各自的本地实现）。"""
    app.add_middleware(AuditContextMiddleware)
