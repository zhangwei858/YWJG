#!/usr/bin/env bash
# 校验网关 TLS 证书与私钥（start-prod.sh 启动网关前调用；也可单独执行）
#
# 检查：文件存在/可读、证书是有效 PEM、24 小时内不过期、证书与私钥配对。
# 用法：./check-certs.sh [证书目录]    默认 <脚本目录>/certs
set -euo pipefail

DIR="${1:-$(cd "$(dirname "$0")" && pwd)/certs}"
CERT="$DIR/fullchain.pem"
KEY="$DIR/privkey.pem"

fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }

[ -r "$CERT" ] || fail "证书不存在或不可读：$CERT（放置 fullchain.pem / privkey.pem 到该目录；测试环境可用 ./gen-self-signed.sh 生成自签证书）"
[ -r "$KEY" ] || fail "私钥不存在或不可读：$KEY"

openssl x509 -in "$CERT" -noout >/dev/null 2>&1 || fail "不是有效证书（PEM）：$CERT"
openssl x509 -in "$CERT" -noout -checkend 86400 >/dev/null 2>&1 || \
  fail "证书已过期或 24 小时内过期：$CERT（请续期后 docker exec ywjg-gateway nginx -s reload）"

CERT_PUB="$(openssl x509 -in "$CERT" -noout -pubkey | openssl sha256)"
KEY_PUB="$(openssl pkey -in "$KEY" -pubout 2>/dev/null | openssl sha256)" || \
  fail "私钥无法解析（需未加密的 PEM）：$KEY"
[ "$CERT_PUB" = "$KEY_PUB" ] || fail "证书与私钥不匹配：$CERT / $KEY"

END="$(openssl x509 -in "$CERT" -noout -enddate | cut -d= -f2)"
echo "[OK] TLS 证书有效（到期：$END）"
