#!/usr/bin/env bash
# 生成仅用于本地/联调的自签 TLS 证书（浏览器会提示不受信任，生产必须换正式证书）
#
# 用法：./gen-self-signed.sh [输出目录]    默认 <脚本目录>/certs
# 生成：fullchain.pem（证书） + privkey.pem（私钥，0600）
set -euo pipefail

DIR="${1:-$(cd "$(dirname "$0")" && pwd)/certs}"
mkdir -p "$DIR"
umask 077

openssl req -x509 -newkey rsa:2048 -nodes -days 825 \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" \
  -keyout "$DIR/privkey.pem" -out "$DIR/fullchain.pem" 2>/dev/null

chmod 600 "$DIR/privkey.pem"
echo "[OK] 自签证书已生成：$DIR/fullchain.pem / $DIR/privkey.pem（仅测试用）"
