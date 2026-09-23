"""运行时读路径自检：真正调用各服务的只读函数，覆盖 PREPARE 检查够不到的动态 SQL。

check_service_sql.py 只能校验"字面量写死的 SQL"；服务里还有大量 f-string 拼接
（筛选条件、分页、排序白名单、批量列名），语法/列名错误只有跑起来才暴露。
本工具按启发式参数把每个只读函数真调一次，DB 报错即判定失败。

用法（需用带 aiomysql 的虚拟环境）：
    .venv/Scripts/python.exe -u tools/mysql-migration/sweep_read_paths.py [--services quota] [--show 30]

只调用名字像"读"的函数（get_/list_/query_/search_/count_/stat_/export_ 等），
并排除任何含写动词的名字；不会碰 seed/sync/insert 一类副作用逻辑。
"""
from __future__ import annotations

import argparse
import asyncio
import importlib
import inspect
import os
import pkgutil
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
READ_PREFIX = ("get_", "list_", "query_", "search_", "count_", "stat_", "stats_",
               "summary", "export_", "check_", "analyze_", "detail_")
WRITE_HINT = ("create", "insert", "update", "delete", "save", "import", "sync",
              "seed", "run", "exec", "submit", "approve", "handle", "upload",
              "build", "refresh", "reset", "migrate", "flush", "write", "set_")

# 必填参数 → 试探值。拿不到合适值的函数记为 skip，不算失败。
PARAM_DEFAULTS = {
    "conn": "__DB__", "session": "__DB__", "db": "__DB__", "tx": "__DB__",
    "user_id": 1, "dept_id": 1, "id": 1, "record_id": 1, "batch_id": 1,
    "alert_id": 1, "rule_id": 1, "plan_id": 1, "report_id": 1, "item_id": 1,
    "org_id": 1, "hospital_id": 1, "physician_id": 1, "doctor_id": 1,
    "indicator_code": "R001", "dept_code": "1001", "month": "2026-01",
    "month_key": "2026-01", "period_start": "2026-01-01", "period_end": "2026-12-31",
    "start_date": "2026-01-01", "end_date": "2026-12-31", "start": "2026-01-01",
    "end": "2026-12-31", "year": 2026, "code": "1001", "keyword": "测试",
    "page": 1, "page_size": 5, "size": 5, "limit": 5, "offset": 0,
    "module": "verify", "category": "all", "status": None, "level": None,
    "view_def_id": 1, "source_id": 1, "table_name": "ods_ba",
    "catalog_type": "level4", "drg_code": "AA1", "adrg_code": "AA1",
    "mdc_code": "AA", "version": "flagship", "sort": "discharge_date",
    "order": "desc", "role": None, "permissions": [], "module_index": 1,
    "drg_group": "AA1", "role_code": "admin",
}
DB_ERRORS = ("pymysql", "aiomysql", "MySQL", "mysql")


def _is_read_only(name: str) -> bool:
    low = name.lower()
    return name.startswith(READ_PREFIX) and not any(w in low for w in WRITE_HINT)


def _modules_of(pkg_root: Path, package: str):
    for mod in pkgutil.walk_packages([str(pkg_root)], prefix=package + "."):
        if mod.ispkg:
            continue
        try:
            yield importlib.import_module(mod.name)
        except Exception as e:
            print(f"  !! 导入失败 {mod.name}: {type(e).__name__}: {e}")


def _scalar_for(ann):
    """给 pydantic 必填字段造一个最小可用值。"""
    import datetime as dt
    import enum
    if isinstance(ann, type) and issubclass(ann, enum.Enum):
        return list(ann)[0]
    if ann in (str, "str", None, inspect._empty):
        return "1"
    if ann in (int, "int"):
        return 1
    if ann in (float, "float"):
        return 1.0
    if ann in (bool, "bool"):
        return False
    if ann in (dt.date, dt.datetime):
        return dt.datetime(2026, 1, 1) if ann is dt.datetime else dt.date(2026, 1, 1)
    return None


def _model_instance(ann):
    """注解是 pydantic 模型时构造一个默认查询对象；不行则返回 None。"""
    try:
        from pydantic import BaseModel
    except ImportError:
        return None
    if not (isinstance(ann, type) and issubclass(ann, BaseModel)):
        return None
    fill = {}
    for name, f in ann.model_fields.items():
        if not f.is_required():
            continue
        v = _scalar_for(f.annotation)
        if v is None:
            return None
        fill[name] = v
    try:
        return ann(**fill)
    except Exception:
        return None


def _args_for(fn, ns) -> tuple[dict | None, str]:
    """返回 (调用参数, 跳过原因)。参数为 None 表示无法构造，跳过。"""
    kwargs = {}
    for p in inspect.signature(fn).parameters.values():
        if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
            return None, "支持 *args/**kwargs，跳过"
        if p.default is not inspect.Parameter.empty:
            continue
        key = p.name.lower()
        if key in PARAM_DEFAULTS:
            v = PARAM_DEFAULTS[key]
            kwargs[p.name] = "__DB__" if v == "__DB__" else v
            continue
        ann = p.annotation
        if isinstance(ann, str):  # from __future__ import annotations
            ann = ns.get(ann.split("[")[0])
        if isinstance(ann, type):
            m = _model_instance(ann)
            if m is not None:
                kwargs[p.name] = m
                continue
        if ann in (int, "int", float, "float"):
            kwargs[p.name] = 1
        elif ann in (str, "str"):
            kwargs[p.name] = "1"
        else:
            guess = _guess_by_name(key)
            if guess is None:
                return None, f"必填参数 {p.name}:{getattr(ann, '__name__', ann)} 无试探值"
            kwargs[p.name] = guess
    return kwargs, ""


def _guess_by_name(key: str):
    """Optional[...] 类型解析不出来时按参数名兜底（取到空结果也没关系，跑得通就是目的）。"""
    if key.endswith("_id") or key == "id":
        return 1
    if key.endswith(("_date", "_start", "_end")) or key in ("start", "end"):
        return "2026-01-01"
    if key.endswith(("_month", "_key", "_period")) or key in ("period", "month"):
        return "2026-01"
    if key.endswith(("_code", "_type", "_no", "_name")) or key in ("role", "category", "status"):
        return "1"
    if key.endswith("_year") or key == "year":
        return 2026
    return None


async def _one(fn, db) -> tuple[str, str]:
    ns = vars(sys.modules.get(fn.__module__) or importlib.import_module(fn.__module__))
    kwargs, why = _args_for(fn, ns)
    if kwargs is None:
        return "SKIP", why
    if "__DB__" in kwargs.values():
        kwargs = {k: (db if v == "__DB__" else v) for k, v in kwargs.items()}
    try:
        r = await asyncio.wait_for(fn(**kwargs), timeout=40)
        n = len(r) if isinstance(r, (list, dict, tuple)) else 1
        return "OK", f"返回 {type(r).__name__}(len={n})" if r is not None else "返回 None"
    except Exception as e:
        kind = type(e).__module__ + "." + type(e).__name__
        is_db = any(d.lower() in kind.lower() for d in DB_ERRORS)
        msg = str(e).replace("\n", " ")[:220]
        return ("SQL-FAIL" if is_db else "OTHER-FAIL"), f"{kind}: {msg}"


async def sweep_service(svc: str, show: int) -> tuple[int, int, int, list[str]]:
    be = ROOT / "services" / svc / "backend"
    for m in [k for k in sys.modules if k == "src" or k.startswith("src.")]:
        del sys.modules[m]
    for p in list(sys.path):
        if "services" in p.replace("\\", "/"):
            sys.path.remove(p)
    sys.path.insert(0, str(ROOT / "packages" / "shared-python"))
    sys.path.insert(0, str(be))
    os.chdir(be)
    os.environ["DB_DEFAULTS_FILE"] = str(Path.home() / ".ywjg" / "mysql-client.cnf")
    os.environ.setdefault("APP_ENV", "development")

    from src.database import db  # 各服务 shim 统一导出模块级 db 池
    await db.connect()
    ok = skip = fail = other = 0
    lines: list[str] = []
    try:
        for pkg in ("src.services", "src.sql", "src.engine", "src.core"):
            pkg_dir = be / pkg.replace(".", "/")
            if not pkg_dir.exists():
                continue
            try:
                importlib.import_module(pkg)
            except Exception as e:
                print(f"  !! 包导入失败 {pkg}: {e}")
                continue
            for mod in _modules_of(pkg_dir, pkg):
                for name, fn in sorted(vars(mod).items()):
                    real = getattr(fn, "__wrapped__", fn)
                    if not (inspect.isfunction(real) and _is_read_only(name)
                            and inspect.iscoroutinefunction(real)):
                        continue
                    label = f"{mod.__name__}.{name}"
                    target = fn if inspect.iscoroutinefunction(fn) else real
                    state, msg = await _one(target, db)
                    if state == "OK":
                        ok += 1
                    elif state == "SKIP":
                        skip += 1
                        lines.append(f"    skip  {label}: {msg}")
                    elif state == "SQL-FAIL":
                        fail += 1
                        lines.append(f"    SQL FAIL {label}: {msg}")
                    else:
                        # 空库上"记录不存在"属预期，只有 SQL 层报错才算迁移缺陷
                        other += 1
                        lines.append(f"    biz   {label}: {msg}")
    finally:
        await db.disconnect()
    print(f"  {svc:<18} OK {ok:>3} | 跳过 {skip:>3} | SQL失败 {fail:>3} | 业务异常 {other:>3}")
    for l in lines[:show]:
        print(l)
    if len(lines) > show:
        print(f"    ...（另有 {len(lines) - show} 条，--show 放大）")
    return ok, skip, fail, lines


async def main() -> int:
    ap = argparse.ArgumentParser(description="只读函数运行时扫掠（动态 SQL 深度测试）")
    ap.add_argument("--services", default="uaca-pre,cooperation-main,administration,quota,bern-drg,data-front")
    ap.add_argument("--show", type=int, default=25, help="每服务打印明细条数")
    ns = ap.parse_args()
    total_fail = 0
    for svc in [s.strip() for s in ns.services.split(",") if s.strip()]:
        _, _, fail, _ = await sweep_service(svc, ns.show)
        total_fail += fail
    print(f"\n合计失败 {total_fail} 条")
    return 1 if total_fail else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
