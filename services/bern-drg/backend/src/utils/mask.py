"""患者隐私脱敏工具（审核 P2-1：患者姓名/病案号明文出接口）。

口径：
- 姓名：保留首字与末字，中间以 * 遮蔽（如 张三→张*、张三丰→张*三、
  欧阳娜娜→欧**娜）；单字名仅保留首字（单字姓保留首字）。
- 病案号：保留前 4 后 2（如 MR20260001→MR20****01）；长度 ≤ 6 的短号
  全遮蔽，避免泄露占比过高的前缀。
- 空值原样返回，不做无意义掩码。

service 层出口统一调用；前端展示无需感知。
"""
from __future__ import annotations


def mask_name(name: str | None) -> str:
    """患者姓名脱敏：保留首字+末字，中间打星；单字名保留首字。"""
    if not name:
        return ""
    s = str(name).strip()
    if len(s) <= 2:
        return s[:1] + "*"
    return s[:1] + "*" * (len(s) - 2) + s[-1:]


def mask_patient_no(patient_no: str | None) -> str:
    """病案号脱敏：保留前 4 后 2；长度 ≤ 6 全遮蔽。"""
    if not patient_no:
        return ""
    s = str(patient_no).strip()
    if len(s) <= 6:
        return "*" * len(s)
    return s[:4] + "*" * (len(s) - 6) + s[-2:]
