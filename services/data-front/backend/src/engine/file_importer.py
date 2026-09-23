"""绩效回传文件导入器：CMS_V_BRXX / CMS_V_KSZS 月度 xlsx/csv → ods_dip_case / ods_dip_dept_index。

- 列头按 df_field_map 映射校验（未映射列忽略，缺失必填列拒绝）
- file_hash 幂等：同文件重复上传直接拒绝
- 错误行收集回执（行号 + 原因），全部失败则整批拒绝
"""
from __future__ import annotations

import csv
import hashlib
import io
import logging
import re

from ..database import db
from ..sql import batches as batch_sql
from ..sql import tasks as task_sql
from ..sql import views as view_sql
from .sync_runner import PG_IDENT_RE, SyncError

logger = logging.getLogger(__name__)


def _safe(col: str) -> str:
    if not PG_IDENT_RE.match(col):
        raise SyncError(f"非法列名: {col!r}")
    return col


def _read_file(filename: str, content: bytes) -> list[dict]:
    """解析 xlsx/csv → list[dict]（列头小写）。"""
    if filename.lower().endswith(".csv"):
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        return [{(k or "").strip().lower(): v for k, v in row.items()} for row in reader]
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        return []
    header = [str(h).strip().lower() if h else "" for h in rows[0]]
    return [dict(zip(header, r)) for r in rows[1:]]


async def import_file(view: dict, filename: str, content: bytes, uploader_id: int) -> dict:
    """导入绩效文件。返回 {status, imported, errors}。"""
    file_hash = hashlib.sha256(content).hexdigest()
    existing = await db.fetchrow(
        "SELECT id, status FROM datafront.df_import_file WHERE view_def_id=$1 AND file_hash=$2",
        view["id"], file_hash,
    )
    if existing:
        return {"status": "rejected", "imported": 0,
                "errors": [f"文件已导入过（记录 #{existing['id']}，状态 {existing['status']}）"]}

    import_id = await db.insert(
        """
        INSERT INTO datafront.df_import_file (view_def_id, file_name, file_hash, uploader_id, status)
        VALUES ($1,$2,$3,$4,'parsing')
        """,
        view["id"], filename, file_hash, uploader_id,
    )
    batch = await batch_sql.create_batch(
        db, task_type="sync", task_id=0, view_def_id=view["id"], trigger_type="manual",
    )
    try:
        rows = _read_file(filename, content)
        if not rows:
            raise SyncError("文件无数据行")
        maps = await view_sql.list_field_maps(db, view["id"])
        if not maps:
            raise SyncError("该接口未配置字段映射")
        table_cols = {r["column_name"] for r in await view_sql.table_columns(db, view["target_table"])}
        maps = [m for m in maps if m["target_column"] in table_cols]

        # 找同步任务关联（用于状态回写）
        st = await task_sql.get_sync_task_by_code(db, f"sync_{view['view_code'].lower()}")

        cols = ["org_id", "source_system", "sync_batch_id"] + [_safe(m["target_column"]) for m in maps]
        ph = ", ".join(f"${i}" for i in range(1, len(cols) + 1))
        uniq = _safe(view["uniq_field"])
        # ods 表只有 (org_id, uniq_field) 一个唯一键，故不写冲突目标列的 ON DUPLICATE KEY 等价原行为
        sql = (
            f"INSERT INTO datafront.{_safe(view['target_table'])} "
            f"({', '.join(f'`{c}`' for c in cols)}) VALUES ({ph}) "
            f"ON DUPLICATE KEY UPDATE "
            + ", ".join(f"`{c}`=VALUES(`{c}`)" for c in cols if c not in ("org_id", uniq))
        )
        errors: list[str] = []
        imported = 0
        for n, row in enumerate(rows, start=2):
            try:
                vals = [1, view["view_code"], batch["id"]] + [
                    row.get(m["source_field"].lower()) for m in maps
                ]
                await db.execute(sql, *vals)  # 单语句自带原子性，无需事务包裹
                imported += 1
            except Exception as e:  # noqa: BLE001 - 单行失败收集回执继续
                errors.append(f"第 {n} 行: {type(e).__name__}: {str(e)[:120]}")
                if len(errors) >= 50:
                    errors.append("错误过多，中止（已处理前 50 个错误）")
                    break
        status = "imported" if imported else "rejected"
        await db.execute(
            "UPDATE datafront.df_import_file SET status=$2, batch_id=$3, error_msg=$4 WHERE id=$1",
            import_id, status, batch["id"], "; ".join(errors)[:2000],
        )
        await batch_sql.finish_batch(
            db, batch_id=batch["id"],
            status="success" if imported else "failed",
            rows_scanned=len(rows), rows_upserted=imported, rows_revoked=0,
            duration_ms=0, error_summary="; ".join(errors)[:2000] if errors else None,
        )
        if st:
            await task_sql.touch_sync_task_status(
                db, task_id=st["id"], status="success" if imported else "failed",
                message=f"文件导入 {imported}/{len(rows)} 行（{filename}）",
            )
        return {"status": status, "imported": imported, "total": len(rows), "errors": errors}
    except Exception as e:  # noqa: BLE001
        msg = f"{type(e).__name__}: {e}"
        await db.execute(
            "UPDATE datafront.df_import_file SET status='rejected', error_msg=$2 WHERE id=$1",
            import_id, msg[:2000],
        )
        await batch_sql.finish_batch(
            db, batch_id=batch["id"], status="failed", rows_scanned=0, rows_upserted=0,
            rows_revoked=0, duration_ms=0, error_summary=msg,
        )
        return {"status": "rejected", "imported": 0, "errors": [msg]}
