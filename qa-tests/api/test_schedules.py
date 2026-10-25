"""排班接口契约：前端 api/schedule.ts 调用的路径必须与后端路由一致。

回归缺陷：后端把「我的排班」注册成 `/schedules/my-t_admin_schedule`（codemod 改名残留），
前端调用 `/schedules/my-schedule`，FastAPI 将其落到 `/{schedule_id}` 的 PUT/DELETE 路由，
返回 405 Method Not Allowed，页面「我的排班」标签直接弹错。
"""
import httpx

BASE = "http://127.0.0.1:8004"
PREFIX = "/api/v1/admin/schedules"


def _get(token: str, path: str) -> httpx.Response:
    return httpx.get(
        f"{BASE}{path}", headers={"Authorization": f"Bearer {token}"}, timeout=20
    )


def test_schedule_list_returns_200(token):
    r = _get(token, PREFIX)
    assert r.status_code == 200, r.text
    assert r.json()["code"] == 200


def test_my_schedule_matches_frontend_path(token):
    r = _get(token, f"{PREFIX}/my-schedule")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["code"] == 200
    assert isinstance(body["data"], list)
