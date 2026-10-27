#!/usr/bin/env python3
"""SPA 静态文件服务器：支持 HTML5 History 路由回退 + API 代理（仅开发环境使用）。

用法：
    python spa_server.py <port> <directory> [host] [--proxy <path_prefix>:<backend_url> ...]

示例：
    python spa_server.py 3001 ./dist --proxy /api/v1/cooperation:http://127.0.0.1:8001

所有非文件请求统一回退到 index.html，由前端 Vue Router 处理客户端路由；
`/api/` 开头的请求只走代理，代理前缀未命中时返回 404 JSON，绝不回落成 HTML。
代理后端不可达时返回固定 JSON 502，异常详情只写日志。
"""
from __future__ import annotations

import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

mimetypes.init()

PROXY_RULES: list[tuple[str, str]] = []
PROXY_TIMEOUT = 30.0
API_PREFIX = '/api/'


def is_api_path(path: str) -> bool:
    """API 路径只认代理，不参与 SPA 回退。"""
    clean = path.split('?', 1)[0].split('#', 1)[0]
    return clean == '/api' or clean.startswith(API_PREFIX)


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
                print("错误: --proxy 格式应为 <path_prefix>:<backend_url>")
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
    """静态文件 + History 回退 + API 代理（不回显目录列表与内部异常）。"""

    # 响应头不再带 SimpleHTTP/<python 版本>
    server_version = 'spa'
    sys_version = ''

    def version_string(self) -> str:
        return self.server_version

    def send_response(self, code: int, message: str | None = None) -> None:
        self._cache_control_sent = False
        super().send_response(code, message)

    def send_header(self, keyword: str, value: str) -> None:
        if keyword.lower() == 'cache-control':
            self._cache_control_sent = True
        super().send_header(keyword, value)

    def end_headers(self) -> None:
        # 后端已自带 Cache-Control 时不重复追加
        if not getattr(self, '_cache_control_sent', False):
            self.send_header('Cache-Control', 'no-cache')
        super().end_headers()

    def translate_path(self, path: str) -> str:
        if is_api_path(path):
            return super().translate_path(path)
        clean = path.split('?', 1)[0].split('#', 1)[0]
        if clean in ('', '/'):
            return super().translate_path('/index.html')
        if not clean.startswith('/assets/'):
            target = os.path.join(self.directory, clean.lstrip('/'))
            if not os.path.exists(target):
                return super().translate_path('/index.html')
        return super().translate_path(path)

    def list_directory(self, path):  # noqa: D401 - 关闭目录列表
        self._send_json(404, {'code': 404, 'message': 'not found'})
        return None

    def do_GET(self) -> None:
        if self._find_proxy(self.path):
            self._proxy_request('GET')
        elif is_api_path(self.path):
            self._send_json(404, {'code': 404, 'message': 'not found'})
        else:
            super().do_GET()

    def do_HEAD(self) -> None:
        if self._find_proxy(self.path):
            self._proxy_request('HEAD')
        elif is_api_path(self.path):
            self._send_json(404, {'code': 404, 'message': 'not found'}, body=False)
        else:
            super().do_HEAD()

    def _find_proxy(self, path: str) -> str | None:
        """查找匹配的代理后端 URL（忽略 query string）。"""
        clean_path = path.split('?')[0].split('#')[0]
        for prefix, backend in PROXY_RULES:
            if clean_path.startswith(prefix):
                return backend
        return None

    def do_POST(self) -> None:
        self._dispatch_write('POST')

    def do_PUT(self) -> None:
        self._dispatch_write('PUT')

    def do_DELETE(self) -> None:
        self._dispatch_write('DELETE')

    def do_PATCH(self) -> None:
        self._dispatch_write('PATCH')

    def do_OPTIONS(self) -> None:
        self._dispatch_write('OPTIONS')

    def _dispatch_write(self, method: str) -> None:
        if self._find_proxy(self.path):
            self._proxy_request(method)
        else:
            self._send_json(405, {'code': 405, 'message': 'method not allowed'},
                            body=method != 'HEAD')

    def _send_json(self, code: int, payload: dict, body: bool = True) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        if body:
            self.wfile.write(data)

    def _proxy_request(self, method: str) -> None:
        """将请求代理到后端。"""
        backend = self._find_proxy(self.path)
        if not backend:
            self._send_json(404, {'code': 404, 'message': 'not found'},
                            body=method != 'HEAD')
            return

        # 读取请求体
        content_length = int(self.headers.get('Content-Length', 0) or 0)
        body = self.rfile.read(content_length) if content_length > 0 else None

        # 构造后端 URL：完整路径透传（前端和后端路径一致）
        backend_url = backend + self.path

        # 转发 headers（排除 hop-by-hop 与 Accept-Encoding：让后端返回 identity，
        # 避免压缩体被 urllib 原样带回却丢掉 Content-Encoding）
        exclude = {'host', 'content-length', 'transfer-encoding', 'connection',
                   'keep-alive', 'accept-encoding'}
        headers = {k: v for k, v in self.headers.items() if k.lower() not in exclude}

        try:
            req = urllib.request.Request(backend_url, data=body, method=method)
            for k, v in headers.items():
                req.add_header(k, v)

            with urllib.request.urlopen(req, timeout=PROXY_TIMEOUT) as resp:
                payload = resp.read()
                self.send_response(resp.status)
                # Content-Length 由下面按实际 payload 重写；Server/Date 也由本服务器生成，
                # 原样转发会出现重复头（Node 客户端直接以 Duplicate Content-Length 拒收）。
                skip = {'transfer-encoding', 'connection', 'content-encoding',
                        'content-length', 'server', 'date'}
                for key, val in resp.getheaders():
                    if key.lower() not in skip:
                        self.send_header(key, val)
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                if method != 'HEAD':
                    self.wfile.write(payload)
        except urllib.error.HTTPError as exc:
            payload = exc.read()
            self.send_response(exc.code)
            self.send_header('Content-Type', exc.headers.get('Content-Type', 'application/json'))
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            if method != 'HEAD':
                self.wfile.write(payload)
        except Exception as exc:  # 详情仅写日志，不回显给客户端
            self.log_error('proxy error %s %s -> %s: %s', method, self.path, backend, exc)
            self._send_json(502, {'code': 502, 'message': 'bad gateway'},
                            body=method != 'HEAD')


class SPAServer(ThreadingHTTPServer):
    """每连接一线程：慢接口不阻塞同源静态资源。"""

    daemon_threads = True
    allow_reuse_address = True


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

    server = SPAServer((host, port), SPAServerHandler)
    print(f"SPA Server: http://{host}:{port}  (根目录: {directory})")
    if proxies:
        print(f"API 代理: {proxies}")
    server.serve_forever()


if __name__ == '__main__':
    main()
