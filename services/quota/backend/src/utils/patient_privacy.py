"""患者隐私工具（P0-D）：姓名 AES-256-GCM 加密落库 + 出口统一解密脱敏。

口径约定：
- 落库：共享层 ywjg_common.security.get_aes().encrypt()，密文格式为
  base64(nonce 12B + ciphertext + tag 16B)，与 uaca-pre 手机号、administration
  医师身份证等敏感字段同一加密通道。
- 出口：服务层统一解密后脱敏返回，不向接口暴露解密明文；解密失败
  （存量明文行 / 脏数据）按明文直接脱敏兜底，保证读出口永无明文全名。
- 脱敏规则：保留首字与末字，中间以 * 代替——两字名「张*」，三字及以上
  「张*三」（固定单星，不泄露姓名长度），单字名原样保留。
"""
from __future__ import annotations

import logging
from typing import Optional

from ..core.security import get_aes

logger = logging.getLogger(__name__)


def encrypt_patient_name(name: Optional[str]) -> Optional[str]:
    """姓名明文 → AES-256-GCM 密文（空值原样返回）。"""
    if not name:
        return name
    return get_aes().encrypt(name)


def mask_plain_name(name: Optional[str]) -> str:
    """明文姓名脱敏：保留首字+末字，中间 * ；单字名保留首字。"""
    if not name:
        return ""
    text = str(name).strip()
    if len(text) <= 1:
        return text
    if len(text) == 2:
        return text[0] + "*"
    return text[0] + "*" + text[-1]


def mask_patient_name(value: Optional[str]) -> str:
    """数据库 patient_name 字段 → 脱敏姓名（读出口统一入口）。

    优先按密文解密后脱敏；解密失败视为存量明文行，直接对明文脱敏兜底
    （数据迁移脚本 encrypt_existing_patient_names.py 执行前后行为一致）。
    """
    if not value:
        return ""
    try:
        return mask_plain_name(get_aes().decrypt(value))
    except Exception:
        # 存量明文（尚未跑迁移脚本）或脏数据：按明文脱敏，不抛出、不落明文日志
        return mask_plain_name(value)
