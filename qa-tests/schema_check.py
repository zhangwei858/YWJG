"""Schema 所有权检查工具 —— docs/数据库Schema所有权与变更约定.md 的自动化 enforcement。

检查规则：
  ERROR            非 owner 服务对他域对象执行写操作（DML），且不在已知违规清单
  ERROR            未加库名限定的跨库引用：MySQL 没有 search_path，裸写他域表会直接
                   报表不存在（迁移前 PG 靠 search_path 兜底，这类写法当时是能跑的）
  ERROR            已知违规清单里已过整改期限的条目（到期即硬失败，CI 变红）
  ERROR            services/api/engine/consume 层出现内联 SQL（规范 §2.1：SQL 收敛 src/sql/；
                   白名单登记的存量在整改期限到期后同样转 ERROR）
  WARN             不在约定文档 3.1 白名单内的新增跨 schema 只读依赖（提醒评审）

用法：python3 qa-tests/schema_check.py   （存在 ERROR 时退出码 1，可接入 CI）
"""
from __future__ import annotations

import ast
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- 配置（与约定文档同步维护）
SERVICES = ["administration", "bern-drg", "cooperation-main", "data-front", "quota", "uaca-pre"]

# 各服务连接的默认库（MySQL 无 search_path：裸表名只可能在默认库里解析到）
DEFAULT_DB = {
    "administration": "admin",
    "bern-drg": "drg",
    "cooperation-main": "public",
    "data-front": "datafront",
    "quota": "quota",
    "uaca-pre": "public",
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

# 跨库只读白名单（约定文档 3.1）：{消费方: {提供方.表, ...}}
ALLOWED_CROSS_READS = {
    "cooperation-main": {
        "admin.t_admin_physician", "admin.t_admin_credential", "admin.t_admin_cred_type",
        "admin.t_admin_incident", "admin.t_admin_policy", "admin.t_admin_superv_plan",
        "admin.t_admin_superv_rec",
        "public.audit_log",    # 审计日志查询页（audit_service 只读）
        "public.sys_config",   # 配置查询页只读（写路径 V-2 已下线，写走 uaca-pre）
    },
    "quota": {
        "drg.t_drg_mr", "drg.t_drg_cn_catalog", "drg.t_drg_dept_dict", "drg.t_drg_perf_ind",
        "drg.t_drg_single_disease", "drg.t_drg_surgery_catalog",
        # 医疗数据分析页（medical_analytics_service）对 DRG 结果层的直读
        "drg.medical_record_fact", "drg.t_drg_cn_drg", "drg.t_drg_cn_drg_weight",
        "drg.t_drg_cn_mdc", "drg.t_drg_group", "drg.t_drg_hqms_single_disease",
        "drg.v_drg_mr_wide",
        # V13：病案读路径物化（medical_record_fact 改读物化表，随 drg_case_batch 批末
        # sp_refresh_mv_medical_record_fact 刷新；t_drg_mr_flat 方案已随 10-31 合并退役）
        "drg.mv_medical_record_fact",
        "admin.t_admin_physician",  # 科室医师计数/在职校验
    },
    "bern-drg": {"quota.t_quota_qc_data", "quota.t_quota_qc_ind"},
    "uaca-pre": {"admin.t_admin_physician"},  # 科室删除前计数医师
    # 各服务对 public 公共表的读由 PUBLIC_READABLE 覆盖
}
PUBLIC_READABLE = {
    "sys_user", "sys_role", "sys_permission", "sys_role_permission",
    "department", "institution",
}

# 已知违规（约定文档 2.4）：{(服务, schema.表): (说明, 整改期限 YYYY-MM-DD)}
# V-1/V-2 已于 2026-10-24 整改（写路由下线），清单置空；今后新增条目必须带期限，
# 超过期限未整改 → ERROR（CI 直接变红），不再允许"永久 KNOWN"。
# V-3（quota 目录导入器直写 drg 域表）已于 2026-09-23 整改：
#   seed_catalogs.py 迁为 tools/seed_drg_catalogs.py 独立运维脚本，建表 DDL 归 bern-drg V3。
# V-4（auth_service 复制簇直写 public.sys_user 登录态）已于 2026-09-23 整改：
#   统一实现收敛至 packages/shared-python/ywjg_common/auth/，services/*/src 内不再有写点。
KNOWN_VIOLATIONS: dict[tuple[str, str], tuple[str, str]] = {}

# 跨域写契约白名单（约定文档 3.2）：{（消费方, "库.表"）: 契约说明}
# 与 KNOWN_VIOLATIONS（历史违规待整改）不同——本清单是已评审登记的常驻跨域写契约。
# 新增条目必须同步登记 docs/数据库Schema所有权与变更约定.md 3.2 节并说明数据流向。
CONTRACT_WRITES = {
    # 质量看板录入契约：质量看板页归属 bern-drg（服务架构全景图），页面录入落
    # quota 域质量数据表（bern-drg 既有跨库读同表）；owner=quota 保留完整读写权。
    # 2026-10-30 整合核实：bern-drg sql/quality.py 仍有 INSERT INTO quota.t_quota_qc_data，契约成立。
    ("bern-drg", "quota.t_quota_qc_data"):
        "质量看板录入契约：bern-drg 页面录入 → quota.t_quota_qc_data（owner=quota 保留读写权）",
}

# 仅触发器可写的对象（任何服务的直接 DML 都违规）
TRIGGER_ONLY = {"audit_log"}

# TRIGGER_ONLY 已登记例外：{(服务, 仓库相对文件路径): 说明}
# 登录失败（含账号不存在）无 sys_user 行变更，触发器无法落审计；
# UACA-020 由 uaca-pre auth_service._audit_login 写精简 INSERT（不含全行 JSON，敏感列查询侧脱敏）
TRIGGER_ONLY_KNOWN = {
    # 2026-10-31 S7 重收敛注：直写语句 AUDIT_LOGIN_INSERT 随重收敛移入 sql/auth.py
    # （auth_service._audit_login 仅调用 builder），直写例外保留。
    ("uaca-pre", "services/uaca-pre/backend/src/sql/auth.py"):
        "UACA-020 登录成功/失败精简审计写点（触发器覆盖不到账号不存在的失败登录）",
}

# ---------------------------------------------------------------- S7 门禁：服务层禁内联 SQL
# 规范 §2.1：SQL 语句只能存在于 backend/src/sql/ 模块（与 db/migration）。
# services/api/engine/consume 四层的字符串字面量出现内联 SQL 即 ERROR——
# 2026-10-31 合并曾把四服务已收敛的 SQL 静默回退进服务层（当时无门禁拦截），本规则防再发。
# 白名单 {(服务, 仓库相对路径): (说明, 整改期限)}：administration 5 个 service 文件为
# S7 未覆盖存量（e77f76d 前即内联），登记限期收敛，到期未改即 ERROR。
INLINE_SQL_RE = re.compile(
    r"(?is)\b(select\s+[\w`*.]+\s+from\s|insert\s+into\s|update\s+\S+\s+set\s"
    r"|delete\s+from\s|replace\s+into\s|call\s+\w+\s*\()")
INLINE_SQL_LAYERS = ("services", "api", "engine", "consume")
INLINE_SQL_WHITELIST: dict[tuple[str, str], tuple[str, str]] = {
    ("administration", "services/administration/backend/src/services/complaint_service.py"):
        ("S7 未覆盖存量，待第二批收敛进 src/sql/", "2026-12-31"),
    ("administration", "services/administration/backend/src/services/credential_service.py"):
        ("S7 未覆盖存量（cred_sql 混用），待第二批收敛进 src/sql/", "2026-12-31"),
    ("administration", "services/administration/backend/src/services/mdt_service.py"):
        ("S7 未覆盖存量，待第二批收敛进 src/sql/", "2026-12-31"),
    ("administration", "services/administration/backend/src/services/notice_service.py"):
        ("S7 未覆盖存量，待第二批收敛进 src/sql/", "2026-12-31"),
    ("administration", "services/administration/backend/src/services/physician_service.py"):
        ("S7 未覆盖存量，待第二批收敛进 src/sql/", "2026-12-31"),
}

# ---------------------------------------------------------------- 扫描引擎
RE_WRITE_LINE = re.compile(
    r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM|TRUNCATE)\s+(`?[a-z_][a-z0-9_]*`?(?:\.`?[a-z_][a-z0-9_]*`?)?)",
    re.I)
RE_READ = re.compile(
    r"\b(?:FROM|JOIN)\s+(`?[a-z_][a-z0-9_]*`?(?:\.`?[a-z_][a-z0-9_]*`?)?)", re.I)
# 迁移脚本里的建表：限定名 `库`.`表`（跨域公共表）与裸名（落本服务默认库）
RE_CREATE_Q = re.compile(r"CREATE TABLE (?:IF NOT EXISTS )?`(\w+)`\.`(\w+)`", re.I)
RE_CREATE_BARE = re.compile(r"CREATE TABLE (?:IF NOT EXISTS )?`(\w+)`\s*\(", re.I)
RE_USE = re.compile(r"^USE\s+`?(\w+)`?\s*;$", re.I)
# 少数模块自带连接（connect_kwargs/create_database 显式指定库），裸名按它自己的库解析
RE_CONN_DB = re.compile(r"(?:connect_kwargs|create_database)\(\s*[\"'](\w+)[\"']")


def load_all_tables() -> set[tuple[str, str]]:
    """(库, 表) 全集——取自各服务将要落地的 MySQL 迁移脚本，不连库。

    迁移脚本按 USE ``库``; 分段（公共表落 public，业务表落本域库），
    所以裸名建表要归到当前 USE 的库，不能一律算成服务默认库。
    """
    tables: set[tuple[str, str]] = set()
    for svc in SERVICES:
        for f in sorted((ROOT / "services" / svc / "backend" / "db" / "migration").glob("*.sql")):
            cur_db = DEFAULT_DB[svc]
            for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
                use = RE_USE.match(line.strip())
                if use:
                    cur_db = use.group(1).lower()
                    continue
                q = RE_CREATE_Q.search(line)
                if q:
                    tables.add((q.group(1).lower(), q.group(2).lower()))
                    continue
                bare = RE_CREATE_BARE.search(line)
                if bare:
                    tables.add((cur_db, bare.group(1).lower()))
    return tables


TABLES = load_all_tables()
DB_BY_TABLE: dict[str, set[str]] = {}
for _db, _tbl in TABLES:
    DB_BY_TABLE.setdefault(_tbl, set()).add(_db)


def resolve(table: str, base_db: str) -> tuple[str, str] | None:
    """表名 -> (库, 表)。MySQL 没有 search_path：裸名只能按连接的默认库解析。

    裸名在默认库里没有、却在别的域库存在时，返回那个库；调用方据此报
    "未加库名限定的跨库引用"——这类写法在 PG 时代靠 search_path 兜底能跑，换 MySQL 必报表不存在。
    """
    name = table.replace("`", "").lower()
    if "." in name:
        sch, tbl = name.split(".", 1)
        return (sch, tbl)
    if (base_db, name) in TABLES:
        return (base_db, name)
    for db in sorted(DB_BY_TABLE.get(name, ())):
        return (db, name)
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

    def unqualified(svc: str, base_db: str, raw: str, resolved: tuple[str, str], loc: str) -> bool:
        """裸名却解析到了别的域库 = MySQL 上必报表不存在；命中则记 ERROR 并返回 True。"""
        if "." in raw or resolved[0] == base_db:
            return False
        errors.append(f"[ERROR] {svc} -> {resolved[0]}.{resolved[1]} : "
                      f"跨库引用未加库名限定（MySQL 无 search_path，需写 `{resolved[0]}`.`{resolved[1]}`） @ {loc}")
        return True

    for svc in SERVICES:
        base = ROOT / "services" / svc / "backend" / "src"
        reads: set[tuple[str, str]] = set()
        for f in sorted(p for p in base.rglob("*.py") if "__pycache__" not in p.parts):
            src = f.read_text(encoding="utf-8", errors="ignore")
            own = RE_CONN_DB.search(src)
            base_db = own.group(1).lower() if own else DEFAULT_DB[svc]
            for ln, line in enumerate(src.splitlines(), 1):
                for m in RE_WRITE_LINE.finditer(line):
                    resolved = resolve(m.group(1), base_db)
                    if not resolved:
                        continue
                    sch, tbl = resolved
                    loc = f"{f.relative_to(ROOT)}:{ln}"
                    if unqualified(svc, base_db, m.group(1), resolved, loc):
                        continue
                    owner = owner_of(sch, tbl)
                    if owner is None:
                        continue
                    obj = f"{sch}.{tbl}"
                    if tbl in TRIGGER_ONLY:
                        tk = (svc, str(f.relative_to(ROOT)).replace("\\", "/"))
                        if tk in TRIGGER_ONLY_KNOWN:
                            knowns.append(f"[KNOWN-VIOLATION] {svc} -> {obj} : 直接 DML（已登记例外） @ {loc} — {TRIGGER_ONLY_KNOWN[tk]}")
                        else:
                            errors.append(f"[ERROR] {svc} -> {obj} : 直接 DML（仅允许触发器写入） @ {loc}")
                    elif owner != svc:
                        if (svc, obj) in CONTRACT_WRITES:
                            knowns.append(f"[CONTRACT] {svc} -> {obj} : 跨域写（已登记契约） @ {loc} — {CONTRACT_WRITES[(svc, obj)]}")
                            continue
                        entry = KNOWN_VIOLATIONS.get((svc, obj))
                        if not entry:
                            errors.append(f"[ERROR] {svc} -> {obj} : 写操作，owner={owner} @ {loc}")
                        else:
                            reason, expires = entry
                            if date.today() > date.fromisoformat(expires):
                                errors.append(
                                    f"[ERROR] {svc} -> {obj} : 已知违规已到期（整改期限 {expires}）"
                                    f" @ {loc} — {reason}")
                            else:
                                knowns.append(
                                    f"[KNOWN-VIOLATION] {svc} -> {obj} : 写操作，owner={owner}"
                                    f" @ {loc} — {reason}（整改期限 {expires}）")
            for m in RE_READ.findall(src):
                r = resolve(m, base_db)
                if not r:
                    continue
                if unqualified(svc, base_db, m, r, f"{f.relative_to(ROOT)}"):
                    continue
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
                warns.append(f"[WARN] {svc} -> {obj} : 新增跨库读取，未在约定 3.1 白名单（需评审）")

    # S7 门禁：服务层禁内联 SQL（services/api/engine/consume 四层，AST 字符串字面量级）
    s7_whitelist: list[str] = []
    for svc in SERVICES:
        base = ROOT / "services" / svc / "backend" / "src"
        for layer in INLINE_SQL_LAYERS:
            for f in sorted(p for p in (base / layer).rglob("*.py") if "__pycache__" not in p.parts):
                try:
                    tree = ast.parse(f.read_text(encoding="utf-8", errors="ignore"))
                except SyntaxError:
                    errors.append(f"[ERROR] {svc} : 语法错误，无法做内联 SQL 检查 @ {f.relative_to(ROOT)}")
                    continue
                locs = [n.lineno for n in ast.walk(tree)
                        if isinstance(n, ast.Constant) and isinstance(n.value, str)
                        and INLINE_SQL_RE.search(n.value)]
                if not locs:
                    continue
                rel = str(f.relative_to(ROOT)).replace("\\", "/")
                loc = f"{rel}:{min(locs)}"
                entry = INLINE_SQL_WHITELIST.get((svc, rel))
                if entry is None:
                    errors.append(f"[ERROR] {svc} -> 服务层内联 SQL（规范 §2.1：SQL 收敛 src/sql/）"
                                  f"共 {len(locs)} 处 @ {loc}")
                elif date.today() > date.fromisoformat(entry[1]):
                    errors.append(f"[ERROR] {svc} -> 服务层内联 SQL 白名单已到期（{entry[1]}）"
                                  f"共 {len(locs)} 处 @ {loc} — {entry[0]}")
                else:
                    s7_whitelist.append(
                        f"[S7-WHITELIST] {svc} : 服务层内联 SQL 存量（{len(locs)} 处）"
                        f"@ {loc} — {entry[0]}（整改期限 {entry[1]}）")

    print("=" * 78)
    print("Schema 所有权检查（依据 docs/数据库Schema所有权与变更约定.md）")
    print("=" * 78)
    for msg in errors:
        print(msg)
    for msg in knowns:
        print(msg)
    for msg in s7_whitelist:
        print(msg)
    for msg in warns:
        print(msg)
    print("-" * 78)
    print(f"结果：ERROR={len(errors)}  KNOWN-VIOLATION={len(knowns)}  "
          f"S7-WHITELIST={len(s7_whitelist)}  WARN={len(warns)}")
    if errors:
        print("退出码 1：存在未登记或已到期的违规写路径")
        return 1
    print("退出码 0：无违规写路径（KNOWN/S7 白清单未过期项见上）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
