"""共享响应契约单测：全局异常处理器各分支的输出形状。

对应审计批次 B1b（六服务 core/exceptions.py 收敛 + CM-022 生产环境不回显内部异常）与
B7b 的 DF-011/DF-031（500 必须带可抄给运维的关联号）。
live 侧只能覆盖到 AppException/422 分支（业务代码会先拦截唯一冲突），
IntegrityError(1062/1451/其他) 与未知异常兜底必须在这里固定——它们正是"500 冒成栈信息 /
校验失败渲染成 [object Object]"的现场。被测对象是 register_exception_handlers 装进真实
FastAPI 应用后的行为，异常用真类真抛，不做任何 mock。
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from pydantic import BaseModel
from pymysql.err import IntegrityError
from starlette.testclient import TestClient

from ywjg_common import exceptions as X
from ywjg_common.config import Settings

_ROOT = Path(__file__).resolve().parents[2]


class Boom(BaseModel):
    """模块级定义：本文件开了 from __future__ import annotations，
    端点注解会被字符串化，FastAPI 只能在模块命名空间里解析它。"""

    boom: str


def _app(*, app_env: str, app_debug: bool, monkeypatch, traced: bool = False) -> TestClient:
    monkeypatch.setattr(X, "get_settings",
                        lambda: Settings(app_env=app_env, app_debug=app_debug))
    app = FastAPI()
    X.register_exception_handlers(app)
    if traced:
        from ywjg_common.audit_context import add_audit_middleware
        add_audit_middleware(app)

    @app.post("/echo")
    async def echo(payload: Boom):
        raise RuntimeError(payload.boom)

    @app.get("/raise/{kind}")
    async def raise_kind(kind: str):
        exc = {
            "auth": X.AuthError, "perm": X.PermissionError_, "not_found": X.NotFoundError,
            "conflict": X.ConflictError, "validation": X.ValidationError,
            "param": X.ParamError, "unavailable": X.ServiceUnavailable,
        }[kind]
        raise exc()

    @app.get("/integrity/{errno}")
    async def integrity(errno: int):
        raise IntegrityError(errno, "Duplicate entry 'x' for key 'username'")

    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(name="client")
def _client(monkeypatch):
    return _app(app_env="development", app_debug=False, monkeypatch=monkeypatch)


def assert_contract(resp, code):
    """HTTP 状态码与 body.code 同源，且只回 {code,message,data} 三键。"""
    assert resp.status_code == code
    body = resp.json()
    assert set(body) == {"code", "message", "data"}
    assert body["code"] == code
    assert body["message"]
    return body


# =====================================================
# 业务异常：状态码与 code 一一对应
# =====================================================
@pytest.mark.parametrize("kind,code", [
    ("auth", 401), ("perm", 403), ("not_found", 404), ("conflict", 409),
    ("validation", 422), ("param", 422), ("unavailable", 503),
])
def test_app_exception_contract(client, kind, code):
    assert_contract(client.get(f"/raise/{kind}"), code)


# =====================================================
# 422：原生 detail 数组收敛为 data.errors
# =====================================================
def test_request_validation_error_shape(client):
    body = assert_contract(client.post("/echo", json={"wrong": 1}), 422)
    assert body["message"] == "参数校验失败"
    assert body["data"]["errors"][0]["field"] == "boom"
    assert [e["type"] for e in body["data"]["errors"]] == ["missing"]


# =====================================================
# 409：唯一冲突/外键拦截不再冒成 500
# =====================================================
def test_integrity_1062_is_409(client):
    assert "唯一字段" in assert_contract(client.get("/integrity/1062"), 409)["message"]


def test_integrity_1451_is_409(client):
    assert "无法删除" in assert_contract(client.get("/integrity/1451"), 409)["message"]


def test_integrity_other_errno_is_500(client):
    assert assert_contract(client.get("/integrity/1045"), 500)["message"] == "服务器内部错误"


# =====================================================
# CM-022：未处理异常只在"debug 且非生产"时回显异常文本
# =====================================================
def test_unknown_exception_silent_by_default(client):
    body = assert_contract(client.post("/echo", json={"boom": "SELECT * FROM sys_user 失败"}), 500)
    assert body["message"] == "服务器内部错误"


def test_unknown_exception_shown_when_debug(monkeypatch):
    c = _app(app_env="development", app_debug=True, monkeypatch=monkeypatch)
    body = assert_contract(c.post("/echo", json={"boom": "内部错误细节"}), 500)
    assert body["message"] == "内部错误细节"


def test_debug_flag_never_leaks_in_production(monkeypatch):
    c = _app(app_env="production", app_debug=True, monkeypatch=monkeypatch)
    body = assert_contract(c.post("/echo", json={"boom": "口令是 abc"}), 500)
    assert body["message"] == "服务器内部错误"


# =====================================================
# DF-011/DF-031：兜底 500 必须带关联号（否则用户报障与日志里的堆栈对不上）
# =====================================================
def test_500_body_and_header_carry_the_same_trace_id(monkeypatch):
    client = _app(app_env="production", app_debug=True, monkeypatch=monkeypatch, traced=True)
    resp = client.post("/echo", json={"boom": "ORA-00942"})
    trace = resp.json()["data"]["trace_id"]
    assert trace and resp.headers["X-Trace-Id"] == trace
    assert resp.json()["message"] == "服务器内部错误", "有 trace_id 不等于可以回显内部异常"


def test_trace_id_differs_per_request(monkeypatch):
    client = _app(app_env="production", app_debug=False, monkeypatch=monkeypatch, traced=True)
    first = client.post("/echo", json={"boom": "a"}).headers["X-Trace-Id"]
    second = client.post("/echo", json={"boom": "b"}).headers["X-Trace-Id"]
    assert first != second, "复用同一个号等于把所有故障并成一次"


def test_4xx_responses_also_carry_the_trace_header(monkeypatch):
    """4xx 由内层 ExceptionMiddleware 渲染，响应头来自中间件的 setdefault。"""
    client = _app(app_env="production", app_debug=False, monkeypatch=monkeypatch, traced=True)
    assert client.get("/raise/not_found").headers["X-Trace-Id"]
    assert client.post("/echo", json={"wrong": 1}).headers["X-Trace-Id"]


def test_trace_id_absent_outside_a_request(monkeypatch):
    """没挂审计中间件（调度器/后台任务直接调用处理器）时不编造关联号。"""
    client = _app(app_env="production", app_debug=False, monkeypatch=monkeypatch)
    resp = client.post("/echo", json={"boom": "a"})
    assert resp.json()["data"] is None
    assert "X-Trace-Id" not in resp.headers


def test_server_error_is_the_shared_5xx_shape():
    """专属 5xx（如 data-front 的源库 502）也必须走同一个出口函数。"""
    resp = X.server_error("源库交互失败：ORA-12541", code=502)
    assert resp.status_code == 502
    body = json.loads(resp.body)
    assert set(body) == {"code", "message", "data"}
    assert body["data"] is None, "不在请求上下文里就不谎称有 trace_id"
    assert "X-Trace-Id" not in resp.headers


# =====================================================
# 收敛闸门：六个服务的 shim 必须转发同一批对象（不是各自复制一份）
# =====================================================
def test_service_shims_reexport_the_same_objects():
    names = {"AuthError", "PermissionError_", "NotFoundError", "ConflictError",
             "ValidationError", "ParamError", "ServiceUnavailable", "AppException",
             "register_exception_handlers", "success", "error"}
    services = sorted(p.name for p in (_ROOT / "services").iterdir()
                      if p.is_dir() and (p / "backend").is_dir())
    assert len(services) == 6, services
    for svc in services:
        py = _ROOT / "services" / svc / "backend" / "src" / "core" / "exceptions.py"
        spec = importlib.util.spec_from_file_location(f"shim_{svc}_exc", py)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert names <= set(dir(mod)), f"{svc} 缺少 {names - set(dir(mod))}"
        # 身份相等才算收敛：异常类若是各服务另写一份，共享层 raise 的异常
        # 不会被本服务的处理器识别（except AuthError 抓不到）
        assert mod.AuthError is X.AuthError, svc
        assert mod.ParamError is X.ParamError, svc
        assert mod.register_exception_handlers is X.register_exception_handlers, svc
