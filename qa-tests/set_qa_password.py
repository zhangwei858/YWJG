"""给测试实例的种子账号设置口令（INFRA-025）。

仓库里的 seed_test_data.sql 不再包含任何可登录的口令/哈希；执行完种子后运行本脚本，
它从 QA_USER / QA_PASS 现算 bcrypt 并写回 public.sys_user.password_hash。

用法：
  QA_USER=user_admin QA_PASS='<本地测试口令>' \
    python qa-tests/set_qa_password.py
数据库连接取 DB_DEFAULTS_FILE / DB_USER+DB_PASSWORD（与 test_dimensions 一致）。
"""
from __future__ import annotations

import os
import sys

import pymysql

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packages", "shared-python"))

from qa_creds import db_config, require_creds  # noqa: E402
from ywjg_common.security import hash_password, verify_password  # noqa: E402


def main() -> int:
    user, pwd = require_creds()
    kw = db_config()
    if kw is None:
        print("未配置数据库凭据：请设置 DB_DEFAULTS_FILE 或 DB_USER + DB_PASSWORD", file=sys.stderr)
        return 2

    host = os.environ.get("DB_HOST", "127.0.0.1")
    port = int(os.environ.get("DB_PORT", "3306"))
    hashed = hash_password(pwd)
    if not verify_password(pwd, hashed):
        print("哈希自检失败，未写库", file=sys.stderr)
        return 1

    conn = pymysql.connect(host=host, port=port, database="public", charset="utf8mb4", **kw)
    try:
        with conn.cursor() as cur:
            n = cur.execute(
                "UPDATE public.sys_user SET password_hash=%s WHERE username=%s AND is_deleted=0",
                (hashed, user),
            )
        if n != 1:
            conn.rollback()
            print(f"未找到唯一账号 {user!r}（影响 {n} 行），未写库", file=sys.stderr)
            return 1
        conn.commit()
    finally:
        conn.close()
    print(f"已更新 {user!r} 的口令哈希（明文未落盘/未打印）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
