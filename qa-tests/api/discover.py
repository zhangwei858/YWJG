"""API 端点自动发现：从 6 个服务的 openapi.json 拉取全部端点清单。"""
import json
import os
import urllib.request

SERVICES = {
    "cooperation-main": "http://localhost:8001",
    "uaca-pre": "http://localhost:8002",
    "quota": "http://localhost:8003",
    "administration": "http://localhost:8004",
    "bern-drg": "http://localhost:8006",
    "data-front": "http://localhost:8007",
}


def discover():
    result = {}
    for name, base in SERVICES.items():
        try:
            with urllib.request.urlopen(f"{base}/openapi.json", timeout=10) as r:
                spec = json.loads(r.read())
            endpoints = []
            for path, methods in spec.get("paths", {}).items():
                for method, op in methods.items():
                    if method in ("get", "post", "put", "delete", "patch"):
                        endpoints.append({
                            "path": path,
                            "method": method.upper(),
                            "summary": op.get("summary", ""),
                        })
            result[name] = {"base": base, "count": len(endpoints), "endpoints": endpoints}
        except Exception as e:
            result[name] = {"base": base, "error": str(e)}
    return result


if __name__ == "__main__":
    data = discover()
    out = {"generated_at": __import__("datetime").datetime.now().isoformat(), "services": data}
    # conftest 读取的是 qa-tests/ 根目录下的清单，写这里避免两份文件不同步
    dest = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "api_endpoints.json")
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    for name, info in data.items():
        if "error" in info:
            print(f"[{name}] ERROR: {info['error']}")
        else:
            gets = sum(1 for e in info["endpoints"] if e["method"] == "GET")
            others = info["count"] - gets
            print(f"[{name}] {info['count']} endpoints (GET={gets}, 写={others})")
