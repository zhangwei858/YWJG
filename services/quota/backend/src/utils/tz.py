"""时区工具（P2-3）：统一按中国时区（UTC+8）取当前日期。

背景：容器默认 UTC，date.today() 在北京时间 0-8 点会落到前一天，
导致月切错月（月度统计/依赖检查口径割裂）。代码层先固化 +8，
容器 TZ 环境变量由部署专项统一修正。
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

# 中国标准时间（CST, UTC+8）
_CN_TZ = timezone(timedelta(hours=8))


def now_cn() -> datetime:
    """当前中国时区时间。"""
    return datetime.now(_CN_TZ)


def today_cn() -> date:
    """当前中国时区日期（替代 date.today()，月切/依赖检查统一口径）。"""
    return now_cn().date()
