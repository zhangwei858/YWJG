"""绩效回传文件导入器：CMS_V_BRXX / CMS_V_KSZS 月度 xlsx/csv → ods_dip_case / ods_dip_dept_index。

口径（B7a 重写）：
- 哈希与解析放进 `asyncio.to_thread`，事件循环不再被一个大文件卡住（DF-009）
- **整批原子**：先全量校验，任何一行/一列不合规 → 整批 `rejected` 且零写入。
  改前逐行自动提交、单行错误只进回执、`imported>0` 就判 success，库里留下半份月度数据
  且监控页看不出来（DF-003）
- 幂等只拦 `status='imported'` 的记录；被拒的同哈希文件复用原记录重跑，
  并发撞 `UNIQUE(view_def_id,file_hash)` 转 409 而不是裸 500（DF-015）
- 转换、必填、主键非空、目标列类型折算统一走 `value_ops`；映射登记的目标列在 ods 表
  不存在直接报错，不再静默丢列（DF-017）
- CSV 编码先按 UTF-8（含 BOM）解，失败退回 GB18030（医院回传多为 GBK）（DF-016）
- 批次记 `task_type='import'`、`batch_id` 全路径回填（含异常分支）（DF-022）
- 写入走 `sync_runner.write_chunked` 的多值 upsert，不再逐行往返（DF-032）
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import io
import logging
import time

from pymysql.err import IntegrityError

from ..core.exceptions import ConflictError
from ..database import db
from ..sql import batches as batch_sql
from ..sql import tasks as task_sql
from ..sql import views as view_sql
from . import sync_runner as runner
from .value_ops import ValueOpError, apply_transform, coerce_to_column
from ywjg_common.security import get_aes

logger = logging.getLogger(__name__)

# 回执里最多列出的错误条数（全批已回滚，多余错误只影响排查体验）
MAX_ERROR_SAMPLES = 50


class ImportError_(Exception):
    """导入前置条件不成立（文件形状、编码、映射配置）——整批拒绝，零写入。"""


# ---------------- 解析（纯 CPU，必须在 to_thread 中调用） ----------------

def _decode_csv(content: bytes) -> str:
    """DF-016：改前只认 utf-8-sig，GBK 的 CSV 第一行非 ASCII 就抛 UnicodeDecodeError 冒成 500。"""
    if content.startswith(b"\xef\xbb\xbf"):
        return content.decode("utf-8-sig")
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return content.decode("gb18030")  # GBK/GB2312 的超集
    except UnicodeDecodeError as exc:
        raise ImportError_(f"CSV 编码无法识别（仅支持 UTF-8 / GB18030）: {exc}") from exc


def _parse_csv(content: bytes) -> tuple[list[str], list[tuple[int, dict]]]:
    reader = csv.reader(io.StringIO(_decode_csv(content)))
    header: list[str] | None = None
    records: list[tuple[int, dict]] = []
    for line_no, raw in enumerate(reader, start=1):
        if header is None:
            header = [str(h).strip().lower() for h in raw]
            if not any(header):
                raise ImportError_("文件表头为空")
            continue
        if not any((c or "").strip() for c in raw):
            continue  # 尾部空行（Excel 导出常见）不计入数据
        if len(raw) > len(header):
            raise ImportError_(
                f"第 {line_no} 行列数（{len(raw)}）超出表头（{len(header)}），"
                "疑似表内混入说明行或分隔符错位")
        records.append((line_no, dict(zip(header, raw))))
    if header is None:
        raise ImportError_("文件为空")
    return header, records


def _parse_xlsx(content: bytes) -> tuple[list[str], list[tuple[int, dict]]]:
    import openpyxl  # 延迟导入：只有 xlsx 分支需要

    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        ws = wb.active
        header: list[str] | None = None
        records: list[tuple[int, dict]] = []
        for line_no, raw in enumerate(ws.iter_rows(values_only=True), start=1):
            cells = list(raw)
            if header is None:
                header = [str(h).strip().lower() if h is not None else "" for h in cells]
                if not any(header):
                    raise ImportError_("文件表头为空")
                continue
            if not any((str(c).strip() if c is not None else "") for c in cells):
                continue
            if len(cells) > len(header):
                raise ImportError_(f"第 {line_no} 行列数（{len(cells)}）超出表头（{len(header)}）")
            records.append((line_no, dict(zip(header, cells))))
        if header is None:
            raise ImportError_("文件为空")
        return header, records
    finally:
        wb.close()


def parse_file(filename: str, content: bytes) -> tuple[list[str], list[tuple[int, dict]]]:
    name = (filename or "").lower()
    if name.endswith(".csv"):
        return _parse_csv(content)
    if name.endswith(".xlsx"):
        return _parse_xlsx(content)
    # DF-016：.xls（BIFF 老格式）openpyxl 读不了，仓库也没有 xlrd；
    # 与其收下再必然失败，接口层与这里都拒——需要导入请另存为 xlsx。
    raise ImportError_("仅支持 xlsx / csv 文件（.xls 老格式不支持，请另存为 xlsx）")


def sha256(content: bytes) -> str:
    """在线程内算哈希（DF-009：50MB 文件是百毫秒~秒级 CPU，不能占事件循环）。"""
    return hashlib.sha256(content).hexdigest()


# ---------------- 映射与校验 ----------------

async def _load_maps(view: dict) -> tuple[list[dict], dict[str, str]]:
    """取字段映射 + 目标表真实列类型；映射登记的目标列若不在 ods 表里直接拒绝（DF-017）。"""
    maps = await view_sql.list_field_maps(db, view["id"])
    if not maps:
        raise ImportError_("该接口未配置字段映射，无法校验列头")
    type_by_col = {r["column_name"]: r["data_type"]
                   for r in await view_sql.table_columns(db, view["target_table"])}
    if not type_by_col:
        raise ImportError_(f"目标表 {view['target_table']} 不存在或无列")
    missing = [m["target_column"] for m in maps if m["target_column"] not in type_by_col]
    if missing:
        raise ImportError_(
            f"字段映射的目标列不存在于 {view['target_table']}: {missing[:5]}"
            "（改前此处静默过滤丢列）")
    return maps, type_by_col


def _check_header(maps: list[dict], header: list[str]) -> None:
    """列头必须覆盖全部已映射源字段（DF-017：缺失列改前静默按 NULL 写入）。"""
    have = set(header)
    absent = [m["source_field"] for m in maps if m["source_field"].lower() not in have]
    if absent:
        raise ImportError_(
            f"文件缺少已映射列 {len(absent)} 个: {absent[:10]}"
            "（请按接口规范补齐列头；确需可选列请先从映射中移除）")


def _is_empty(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


def build_records(maps: list[dict], type_by_col: dict[str, str],
                  records: list[tuple[int, dict]]) -> tuple[list[dict], list[str]]:
    """逐行折算值（transform → 类型折算 → 必填/主键非空）。

    返回 (可直接入库的行, 错误列表)。有错误时调用方整批拒绝，这里不写库。
    """
    encryptor = get_aes().encrypt  # transform=encrypt 与同步路径同一把密钥、同一口径
    errors: list[str] = []
    clean: list[dict] = []
    for line_no, row in records:
        try:
            values = {}
            for m in maps:
                col = m["target_column"]
                kind = m.get("transform_type") or "direct"
                v = apply_transform(row.get(m["source_field"].lower()), kind,
                                    encryptor=encryptor if kind == "encrypt" else None)
                v = coerce_to_column(v, type_by_col.get(col), col)
                if (m.get("required_yn") or 0) == 1 and _is_empty(v):
                    raise ValueOpError(f"必填列 {col} 为空")
                if (m.get("pk_yn") or 0) == 1 and _is_empty(v):
                    # 唯一键成员为空时 MySQL 唯一索引判不相等，重复行会永久堆积（DF-024）
                    raise ValueOpError(f"主键列 {col} 为空（该列参与唯一键，空值会导致重复堆积）")
                values[col] = v
            clean.append(values)
        except ValueOpError as exc:
            # line_no 是**文件物理行号**（表头占第 1 行），与 Excel 里看到的行号一致，
            # 回执里不要再减 1 变成"数据序号"——运维对着文件找行时差一行就是另一条数据
            errors.append(f"第 {line_no} 行: {exc}"[:200])
            if len(errors) >= MAX_ERROR_SAMPLES:
                errors.append(f"错误已达 {MAX_ERROR_SAMPLES} 条上限，停止校验（整批不入库）")
                break
    return clean, errors


# ---------------- 导入记录（DF-015 幂等口径） ----------------

async def _claim_record(view: dict, filename: str, file_hash: str,
                        uploader_id: int) -> tuple[int, dict | None]:
    """复用/新建导入记录，返回 (import_id, 已导入记录或 None)。

    只把 `status='imported'` 当既成事实拒绝；被拒过的同哈希文件复用原行重跑，
    避免撞 `UNIQUE(view_def_id,file_hash)`（DF-015 的"失败文件永不可重试"）。
    """
    existing = await db.fetchrow(
        "SELECT id, status, batch_id FROM datafront.df_import_file"
        " WHERE view_def_id=$1 AND file_hash=$2",
        view["id"], file_hash,
    )
    if existing is not None and existing["status"] == "imported":
        return int(existing["id"]), existing
    if existing is not None:
        await db.execute(
            "UPDATE datafront.df_import_file "
            "SET file_name=$2, status='parsing', error_msg=NULL, batch_id=NULL WHERE id=$1",
            existing["id"], filename,
        )
        return int(existing["id"]), None
    try:
        new_id = await db.insert(
            """
            INSERT INTO datafront.df_import_file (view_def_id, file_name, file_hash, uploader_id, status)
            VALUES ($1,$2,$3,$4,'parsing')
            """,
            view["id"], filename, file_hash, uploader_id,
        )
    except IntegrityError as exc:  # 并发：另一笔刚插入同哈希 → 409，不冒 500（DF-015）
        raise ConflictError("同名文件的导入正在进行中，请等待本次跑批结束后再查看结果") from exc
    return int(new_id), None


# ---------------- 主入口 ----------------

async def import_file(view: dict, filename: str, content: bytes, uploader_id: int) -> dict:
    """导入绩效文件。

    返回 {status: imported|rejected|duplicate, imported, total, errors, batch_id, import_id}
    duplicate 不重复解析，`total` 为 None（文件内容未读），`batch_id` 指向首次成功导入的批次。
    """
    started = time.monotonic()
    file_hash = await asyncio.to_thread(sha256, content)

    import_id, done = await _claim_record(view, filename, file_hash, uploader_id)
    if done is not None:
        return {"status": "duplicate", "imported": 0, "total": None,
                "errors": [f"文件已导入成功（记录 #{done['id']}），重复上传按幂等拒绝"],
                "batch_id": done.get("batch_id"), "import_id": import_id}

    # 建批前先坐实批次↔同步任务的关系：失败批次同样要能在任务页/监控页对得上（DF-022），
    # 改前 task_id 只在成功分支回填，被拒的批次挂 0 无法追溯
    st = await task_sql.get_sync_task_by_code(db, f"sync_{view['view_code'].lower()}")
    batch = await batch_sql.create_batch(
        db, task_type="import", task_id=(st["id"] if st else 0),
        view_def_id=view["id"], trigger_type="manual",
    )
    batch_id = batch["id"]
    records: list = []
    try:
        # 解析排在台账与批次之后：形状都不对的文件（列头空、行列数溢出、编码认不出）
        # 也要在导入台账留下文件名和原因，而不是抛穿接口层冒成裸 500（DF-003/DF-016）
        header, records = await asyncio.to_thread(parse_file, filename, content)
        if not records:
            raise ImportError_("文件无数据行")
        maps, type_by_col = await _load_maps(view)
        _check_header(maps, header)
        clean, errors = build_records(maps, type_by_col, records)
        if errors:
            raise ImportError_(
                f"{len(errors)} 处数据不合规（示例：{' | '.join(errors[:5])}）")

        plan = runner.value_plan(view["target_table"],
                                 [m["target_column"] for m in maps], type_by_col)
        async with db.transaction() as conn:  # 整批一个事务（DF-003）
            written = await runner.write_chunked(conn, plan, clean, batch_id, view["view_code"])

        duration = int((time.monotonic() - started) * 1000)
        await db.execute(
            "UPDATE datafront.df_import_file SET status='imported', batch_id=$2, error_msg=NULL WHERE id=$1",
            import_id, batch_id,
        )
        await batch_sql.finish_batch(
            db, batch_id=batch_id, status="success", rows_scanned=len(records),
            rows_upserted=written, rows_revoked=0, duration_ms=duration, error_summary=None,
        )
        if st:
            await task_sql.touch_sync_task_status(
                db, task_id=st["id"], status="success",
                message=f"文件导入 {written}/{len(records)} 行（{filename}）")
        return {"status": "imported", "imported": written, "total": len(records),
                "errors": [], "batch_id": batch_id, "import_id": import_id}
    except ImportError_ as exc:
        return await _reject(import_id, batch_id, records, str(exc), started, st)
    except Exception as exc:  # noqa: BLE001 - 意外失败同样整批回滚并如实落库
        logger.exception("文件导入异常 %s/%s", view.get("view_code"), filename)
        return await _reject(import_id, batch_id, records,
                             f"{type(exc).__name__}: {exc}", started, st)


async def _reject(import_id: int, batch_id: int, records: list, msg: str,
                  started: float, st: dict | None) -> dict:
    """整批拒绝：状态、批次、任务状态三处一致（DF-022 要求失败路径也回填 batch_id）。"""
    duration = int((time.monotonic() - started) * 1000)
    await db.execute(
        "UPDATE datafront.df_import_file SET status='rejected', batch_id=$2, error_msg=$3 WHERE id=$1",
        import_id, batch_id, msg[:2000],
    )
    await batch_sql.finish_batch(
        db, batch_id=batch_id, status="failed", rows_scanned=len(records),
        rows_upserted=0, rows_revoked=0, duration_ms=duration, error_summary=msg[:2000],
    )
    if st:
        await task_sql.touch_sync_task_status(db, task_id=st["id"], status="failed",
                                             message=msg[:500])
    return {"status": "rejected", "imported": 0, "total": len(records),
            "errors": [msg], "batch_id": batch_id, "import_id": import_id}
