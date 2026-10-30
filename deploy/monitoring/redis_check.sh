#!/usr/bin/env bash
# 医务监管系统 — Redis 容量告警（INFRA-021）
#
# Redis 用 noeviction 策略：内存写满时新写入直接报错，不会静默淘汰 refresh 令牌。
# 本脚本按 used_memory / maxmemory 计算占用率，超阈值退出 1，便于挂 cron/监控告警。
#
# 用法：
#   ./redis_check.sh            # 默认阈值 80%
#   ./redis_check.sh 90         # 自定义阈值
#   REDIS_CONTAINER=med-redis ./redis_check.sh
#
# 退出码：0 正常；1 超阈值；2 参数错误；3 无法读取 Redis。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ENV_CONF="${ENV_CONF:-$SCRIPT_DIR/../../env.conf}"
THRESHOLD="${1:-80}"
CONTAINER="${REDIS_CONTAINER:-med-redis}"

case "$THRESHOLD" in
  ''|*[!0-9]*) echo "[ERROR] 阈值必须是 0-100 的整数（收到：$THRESHOLD）" >&2; exit 2 ;;
esac
{ [ "$THRESHOLD" -ge 1 ] && [ "$THRESHOLD" -le 100 ]; } || {
  echo "[ERROR] 阈值必须在 1-100 之间（收到：$THRESHOLD）" >&2; exit 2;
}

# 只 grep 不 source：口令含 $ / 反引号时 source 会被 shell 展开（同 backup.sh）
# 键不存在时 grep 返回 1，pipefail 下会让整条赋值失败，故显式兜底
conf_get() { { grep -E "^[[:space:]]*$1=" "$ENV_CONF" 2>/dev/null || true; } | tail -1 | cut -d= -f2- | tr -d '\r'; }
REDIS_PASS="$(conf_get REDIS_PASSWORD)"
[ -n "$REDIS_PASS" ] || { echo "[ERROR] REDIS_PASSWORD 未配置（$ENV_CONF）" >&2; exit 3; }

# REDISCLI_AUTH 通过环境变量传入，不出现在 redis-cli 命令行
if ! INFO=$(docker exec -e REDISCLI_AUTH="$REDIS_PASS" "$CONTAINER" redis-cli INFO memory 2>/dev/null); then
  echo "[ERROR] 无法读取 $CONTAINER 的 INFO memory（容器未运行或口令不符）" >&2
  exit 3
fi

field() { printf '%s\n' "$INFO" | awk -F: -v k="$1" '$1 == k { gsub(/\r/, "", $2); print $2; exit }'; }
USED=$(field used_memory)
MAX=$(field maxmemory)

case "$USED" in ''|*[!0-9]*) echo "[ERROR] 无法解析 used_memory" >&2; exit 3 ;; esac
case "$MAX" in ''|*[!0-9]*) echo "[ERROR] 无法解析 maxmemory" >&2; exit 3 ;; esac
if [ "$MAX" -eq 0 ]; then
  echo "[WARN] maxmemory=0（未限制）：noeviction 下不会淘汰令牌，但写满会耗尽宿主内存；建议设置上限"
  exit 0
fi

PCT=$(awk -v u="$USED" -v m="$MAX" 'BEGIN { printf "%.1f", u * 100 / m }')
TOP=$(awk -v a="$PCT" -v b="$THRESHOLD" 'BEGIN { print (a >= b) ? 1 : 0 }')
echo "Redis 内存占用 ${PCT}%（used=${USED}B / max=${MAX}B，阈值 ${THRESHOLD}%，策略 noeviction）"
if [ "$TOP" = "1" ]; then
  echo "[ALERT] Redis 内存占用已达 ${PCT}%：继续增长将拒绝写入，refresh 令牌/调度锁会失败" >&2
  exit 1
fi
exit 0
