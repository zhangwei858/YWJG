"""T2 补充安全专项：登录暴破限流 + 敏感字段脱敏抽查（一次性脚本）"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

LOGIN = "http://localhost:8001/api/v1/cooperation/auth/login"

# 1) 连续 20 次错误密码，观察是否有限流/锁定
codes = []
for i in range(20):
    req = urllib.request.Request(LOGIN, method="POST",
        data=json.dumps({"username": "user_admin", "password": "WRONG_x_" + str(i)}).encode(),
        headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=5)
        codes.append(r.status)
    except urllib.error.HTTPError as e:
        codes.append(e.status)
    except Exception as e:
        codes.append(str(e)[:20])
from collections import Counter
print("brute20:", dict(Counter(codes)), "| 429=", codes.count(429), "| last5=", codes[-5:])

# 2) 敏感字段脱敏：登录后查医师列表（administration）
_user, _pwd = require_creds()
req = urllib.request.Request(LOGIN, method="POST",
    data=json.dumps({"username": _user, "password": _pwd}).encode(),
    headers={"Content-Type": "application/json"})
body = json.load(urllib.request.urlopen(req, timeout=5))
d = body.get("data", body)
tok = d.get("access_token") or d.get("tokens", {}).get("access_token")

req = urllib.request.Request("http://localhost:8004/api/v1/admin/physicians?page=1&page_size=5",
                              headers={"Authorization": f"Bearer {tok}"})
rows = json.load(urllib.request.urlopen(req, timeout=5))
items = rows.get("data", rows).get("items", [])
leaks = []
for r in items[:5]:
    for k, v in r.items():
        if isinstance(v, str) and (len(v) == 11 and v.isdigit() or (len(v) >= 15 and v[:1].isdigit() and v[-1:].islower() and "x" not in v.lower())):
            leaks.append((k, v[:3] + "***"))
print("physicians rows:", len(items), "| suspect unmasked:", leaks if leaks else "none")
