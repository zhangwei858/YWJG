"""Schema 所有权检查工具 —— docs/数据库Schema所有权与变更约定.md 的自动化 enforcement。

检查规则：
  ERROR            非 owner 服务对他域对象执行写操作（DML），且不在已知违规清单
  KNOWN-VIOLATION  约定文档 2.4 节列出的历史违规（整改后清单置空，转为 ERROR）
  WARN             不在约定文档 3.1 白名单内的新增跨 schema 只读依赖（提醒评审）

用法：python3 qa-tests/schema_check.py   （存在 ERROR 时退出码 1，可接入 CI）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- 配置（与约定文档同步维护）
SERVICES = ["administration", "bern-drg", "cooperation-main", "quota", "uaca-pre"]

SEARCH_PATH = {
    "administration": ["admin", "public"],
    "bern-drg": ["drg", "quota", "public"],
    "cooperation-main": ["public", "admin"],
    "quota": ["quota", "drg", "public"],
    "uaca-pre": ["public"],
}

# 域 schema owner（约定文档 2.1）
SCHEMA_OWNER = {"admin": "administration", "drg": "bern-drg", "quota": "quota"}

# public 对象 owner（约定文档 2.2）
PUBLIC_OWNER = {
    "sys_user": "uaca-pre",
    "sys_role": "uaca-pre",
    "sys_role_permission": "uaca-pre",
    "sys_permission": "uaca-pre",
    "sys_config": "uaca-pre",
    "dict_item": "uaca-pre",
    "department": "administration",
    "institution": "cooperation-main",
    # audit_log 家族（主表/分区）归 uaca-pre，且仅允许触发器写入
    "audit_log": "uaca-pre",
    "audit_log_pmax": "uaca-pre",
}

# 跨 schema 只读白名单（约定文档 3.1）：{消费方: {提供方.schema.表, ...}}
ALLOWED_CROSS_READS = {
    "cooperation-main": {
        "admin.t_admin_physician", "admin.t_admin_credential", "admin.t_admin_cred_type",
        "admin.t_admin_incident", "admin.t_admin_policy", "admin.t_admin_superv_plan",
        "admin.t_admin_superv_rec",
    },
    "quota": {
        "drg.t_drg_mr", "drg.t_drg_cn_catalog", "drg.t_drg_dept_dict", "drg.t_drg_perf_ind",
        "drg.t_drg_single_disease", "drg.t_drg_surgery_catalog",
    },
    "bern-drg": {"quota.t_quota_qc_data", "quota.t_quota_qc_ind"},
    # 各服务对 public 公共表的读由 PUBLIC_READABLE 覆盖
}
PUBLIC_READABLE = {
    "sys_user", "sys_role", "sys_permission", "sys_role_permission",
    "department", "institution",
}

# 已知违规（约定文档 2.4，整改后置空）：{(服务, schema.表): 说明}
KNOWN_VIOLATIONS = {
    ("quota", "public.department"):
        "V-1 quota 的 department 写路径待下线（保留 GET，写走 administration API）",
    ("cooperation-main", "public.sys_config"):
        "V-2 cooperation-main 的 sys_config 写路径待下线（配置修改走 uaca-pre）",
}

# 仅触发器可写的对象（任何服务的直接 DML 都违规）
TRIGGER_ONLY = {"audit_log"}

# ---------------------------------------------------------------- 扫描引擎
RE_WRITE = re.compile(
    r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM|TRUNCATE)\s+([a-z_][a-z0-9_]*)", re.I)
RE_READ = re.compile(r"\b(?:FROM|JOIN)\s+([a-z_][a-z0-9_]*)", re.I)
RE_WRITE_LINE = re.compile(
    r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM|TRUNCATE)\s+([a-z_][a-z0-9_]*)", re.I)


def load_all_tables() -> set[tuple[str, str]]:
    """从初始化脚本收集 (schema, table) 全集，用于裸表名解析。"""
    init = (ROOT / "docs" / "数据库初始化脚本.sql").read_text()
    return set(re.findall(r'CREATE TABLE IF NOT EXISTS "(\w+)"\."(\w+)"', init))


TABLES = load_all_tables()


def resolve(table: str, svc: str) -> tuple[str, str] | None:
    """按服务 search_path 解析表名 -> (schema, table)。"""
    if "." in table:
        sch, t = table.split(".", 1)
        return (sch, t) if (sch, t) in TABLES or sch in SCHEMA_OWNER else None
    for s in SEARCH_PATH[svc]:
        if (s, table) in TABLES:
            return (s, table)
    return None


def owner_of(sch: str, tbl: str) -> str | None:
    if sch == "public":
        for prefix, owner in PUBLIC_OWNER.items():
            if tbl == prefix or tbl.startswith(prefix + "_p2"):
                return owner
        return None
    return SCHEMA_OWNER.get(sch)


def main() -> int:
    errors: list[str] = []
    knowns: list[str] = []
    warns: list[str] = []

    for svc in SERVICES:
        base = ROOT / "services" / svc / "backend" / "src"
        reads: set[tuple[str, str]] = set()
        for f in sorted(p for p in base.rglob("*.py") if "__pycache__" not in p.parts):
            for ln, line in enumerate(f.read_text().splitlines(), 1):
                for m in RE_WRITE_LINE.finditer(line):
                    resolved = resolve(m.group(1), svc)
                    if not resolved:
                        continue
                    sch, tbl = resolved
                    owner = owner_of(sch, tbl)
                    if owner is None:
                        continue
                    obj = f"{sch}.{tbl}"
                    loc = f"{f.relative_to(ROOT)}:{ln}"
                    if tbl in TRIGGER_ONLY:
                        errors.append(f"[ERROR] {svc} -> {obj} : 直接 DML（仅允许触发器写入） @ {loc}")
                    elif owner != svc:
                        msg = f"[KNOWN-VIOLATION] {svc} -> {obj} : 写操作，owner={owner} @ {loc} — {KNOWN_VIOLATIONS.get((svc, obj), '')}" \
                            if (svc, obj) in KNOWN_VIOLATIONS else \
                            f"[ERROR] {svc} -> {obj} : 写操作，owner={owner} @ {loc}"
                        (knowns if (svc, obj) in KNOWN_VIOLATIONS else errors).append(msg)
            for m in RE_READ.findall(f.read_text()):
                r = resolve(m, svc)
                if r:
                    reads.add(r)

        # 跨域读白名单检查
        for sch, tbl in sorted(reads):
            owner = owner_of(sch, tbl)
            if owner is None or owner == svc:
                continue
            obj = f"{sch}.{tbl}"
            if sch == "public" and tbl in PUBLIC_READABLE:
                continue
            if obj not in ALLOWED_CROSS_READS.get(svc, set()):
                warns.append(f"[WARN] {svc} -> {obj} : 新增跨 schema 读取，未在约定 3.1 白名单（需评审）")

    print("=" * 78)
    print("Schema 所有权检查（依据 docs/数据库Schema所有权与变更约定.md）")
    print("=" * 78)
    for msg in errors:
        print(msg)
    for msg in knowns:
        print(msg)
    for msg in warns:
        print(msg)
    print("-" * 78)
    print(f"结果：ERROR={len(errors)}  KNOWN-VIOLATION={len(knowns)}  WARN={len(warns)}")
    if errors:
        print("退出码 1：存在未登记的违规写路径")
        return 1
    print("退出码 0：无未登记违规（KNOWN 项见约定 2.4 整改计划）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
