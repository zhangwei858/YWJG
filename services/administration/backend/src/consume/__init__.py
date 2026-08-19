"""administration 消费任务模块（datafront 跑批调度中心契约实现）。"""
from .scheduler import start_consume_scheduler, stop_consume_scheduler

__all__ = ["start_consume_scheduler", "stop_consume_scheduler"]
