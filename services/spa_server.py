#!/usr/bin/env python3
"""SPA 静态文件服务器：支持 HTML5 History 路由回退 + API 代理。

用法：
    python spa_server.py <port> <directory> [host] [--proxy <path_prefix>:<backend_url> ...]

示例：
    python spa_server.py 3001 ./dist --proxy /api/v1/cooperation:http://localhost:8001

所有非文件请求统一回退到 index.html，由前端 Vue Router 处理客户端路由。
/api 开头的请求代理到后端服务。
"""
from __future__ import annotations

import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from http.server import HTTPServer, SimpleHTTPRequestHandler

mimetypes.init()

PROXY_RULES: list[tuple[str, str]] = []


def parse_args(argv: list[str]) -> tuple[int, str, str, list[tuple[str, str]]]:
    """解析命令行参数：port, directory, host, proxy_rules"""
    args = argv[1:]
    port = 3001
    directory = '.'
    host = '0.0.0.0'
    proxies: list[tuple[str, str]] = []

    i = 0
    while i < len(args):
        if args[i] == '--proxy' and i + 1 < len(args):
            i += 1
            parts = args[i].split(':', 2)
            if len(parts) >= 2:
                proxies.append((parts[0], parts[1] + (':' + parts[2] if len(parts) > 2 else '')))
            else:
                print(f"错误: --proxy 格式应为 <path_prefix>:<backend_url>")
                sys.exit(1)
        elif args[i] == '--port':
            i += 1
            if i < len(args):
                port = int(args[i])
        elif args[i] == '--host':
            i += 1
            if i < len(args):
                host = args[i]
        elif not args[i].startswith('--'):
            if port == 3001 and directory == '.':
                # 第一个非-flag 参数是端口
                try:
                    port = int(args[i])
                except ValueError:
                    directory = args[i]
            elif directory == '.':
                directory = args[i]
        i += 1

    return port, directory, host, proxies


class SPAServerHandler(SimpleHTTPRequestHandler):
    """覆盖 translate_path，对未找到文件的请求回退到 index.html。"""

    def translate_path(self, path: str) -> str:
        if path == '/':
            path = '/index.html'
        elif not path.startswith('/assets/') and not os.path.exists(os.path.join(self.directory, path.lstrip('/'))):
            path = '/index.html'
        return super().translate_path(path)

    def do_GET(self) -> None:
        if self._find_proxy(self.path):
            self._proxy_request('GET')
        else:
            super().do_GET()

    def end_headers(self) -> None:
        self.send_header('Cache-Control', 'no-cache')
        super().end_headers()

    def _find_proxy(self, path: str) -> str | None:
        """查找匹配的代理后端 URL（忽略 query string）。"""
        clean_path = path.split('?')[0].split('#')[0]
        for prefix, backend in PROXY_RULES:
            if clean_path.startswith(prefix):
                return backend
        return None

    def do_POST(self) -> None:
        if self._find_proxy(self.path):
            self._proxy_request('POST')
        else:
            self.send_error(405, "Method Not Allowed")

    def do_PUT(self) -> None:
        if self._find_proxy(self.path):
            self._proxy_request('PUT')
        else:
            self.send_error(405, "Method Not Allowed")

    def do_DELETE(self) -> None:
        if self._find_proxy(self.path):
            self._proxy_request('DELETE')
        else:
            self.send_error(405, "Method Not Allowed")

    def do_PATCH(self) -> None:
        if self._find_proxy(self.path):
            self._proxy_request('PATCH')
        else:
            self.send_error(405, "Method Not Allowed")

    def do_OPTIONS(self) -> None:
        if self._find_proxy(self.path):
            self._proxy_request('OPTIONS')
        else:
            self.send_error(405, "Method Not Allowed")

    def _proxy_request(self, method: str) -> None:
        """将请求代理到后端。"""
        backend = self._find_proxy(self.path)
        if not backend:
            self.send_error(404, "Not found")
            return

        # 读取请求体
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length) if content_length > 0 else None

        # 构造后端 URL：完整路径透传（前端和后端路径一致）
        backend_url = backend + self.path

        # 转发 headers（排除 hop-by-hop）
        exclude = {'host', 'content-length', 'transfer-encoding', 'connection', 'keep-alive'}
        headers = {k: v for k, v in self.headers.items() if k.lower() not in exclude}

        try:
            req = urllib.request.Request(backend_url, data=body, method=method)
            for k, v in headers.items():
                req.add_header(k, v)

            with urllib.request.urlopen(req, timeout=30) as resp:
                self.send_response(resp.status)
                for key, val in resp.getheaders():
                    if key.lower() not in {'transfer-encoding', 'connection', 'content-encoding'}:
                        self.send_header(key, val)
                self.end_headers()
                self.wfile.write(resp.read())
        except urllib.error.HTTPError as e:
            self.send_response(e.code)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(e.read())
        except Exception as e:
            self.send_error(502, f"Bad gateway: {e}")


def main() -> None:
    global PROXY_RULES

    # 解析参数
    if len(sys.argv) >= 3 and not sys.argv[1].startswith('--'):
        try:
            port = int(sys.argv[1])
        except ValueError:
            port = 3001
        directory = sys.argv[2]
        host = sys.argv[3] if len(sys.argv) > 3 and not sys.argv[3].startswith('--') else '0.0.0.0'
        proxies = []
        i = 3
        while i < len(sys.argv):
            if sys.argv[i] == '--proxy' and i + 1 < len(sys.argv):
                i += 1
                parts = sys.argv[i].split(':', 2)
                if len(parts) >= 2:
                    proxies.append((parts[0], parts[1] + (':' + parts[2] if len(parts) > 2 else '')))
            i += 1
    else:
        port, directory, host, proxies = parse_args(sys.argv)

    if not os.path.isdir(directory):
        print(f"错误: 目录不存在: {directory}")
        sys.exit(1)

    PROXY_RULES = proxies

    # chdir 是 translate_path 正确解析路径的关键
    os.chdir(directory)
    SPAServerHandler.directory = directory
    SPAServerHandler.extensions_map = mimetypes.types_map.copy()
    # Windows 注册表常把 .js 映射为 text/plain，浏览器严格 MIME 校验会拒绝加载 ES module
    SPAServerHandler.extensions_map.update({
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".css": "text/css",
        ".html": "text/html",
        ".json": "application/json",
        ".svg": "image/svg+xml",
        ".wasm": "application/wasm",
    })

    server = HTTPServer((host, port), SPAServerHandler)
    print(f"SPA Server: http://{host}:{port}  (根目录: {directory})")
    if proxies:
        print(f"API 代理: {proxies}")
    server.serve_forever()


if __name__ == '__main__':
    main()
