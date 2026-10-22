"""医师服务：CRUD、状态变更、教育经历、导入导出。"""
from __future__ import annotations

import io
import logging
from datetime import date
from typing import Any, Optional

from openpyxl import Workbook, load_workbook

from ..core.exceptions import (
    ConflictError,
    NotFoundError,
    ValidationError,
)
from ..core.security import get_aes
from ..database import db
from src.schemas.physician import (
    EducationCreate,
    EducationOut,
    EducationUpdate,
    PhysicianCreate,
    PhysicianDetail,
    PhysicianListQuery,
    PhysicianOut,
    PhysicianStatusChange,
    PhysicianUpdate,
    TitleChangeCreate,
)
from ..sql import physicians as sql
from ..sql import title_log as title_log_sql

logger = logging.getLogger(__name__)

GENDER_MAP = {1: "男", 2: "女"}
STATUS_MAP = {1: "在职", 2: "离职", 3: "休假", 4: "停职"}


# =====================================================
# 列表
# =====================================================
async def list_physicians(q: PhysicianListQuery, org_id: int | None = None) -> dict:
    """分页查询医师列表。"""
    where = ""
    args: list[Any] = []
    idx = 1

    # 机构隔离
    if org_id is not None:
        where += f" AND (p.org_id = ${idx} OR p.org_id IS NULL) "
        args.append(org_id)
        idx += 1

    if q.keyword:
        # 注意：三个 LIKE 共用同一个参数（同名占位）
        where += f" AND (name LIKE ${idx} OR physician_code LIKE ${idx} OR practitioner_no LIKE ${idx}) "
        args.append(f"%{q.keyword}%")
        idx += 1

    if q.dept_id is not None:
        where += f" AND dept_id = ${idx} "
        args.append(q.dept_id)
        idx += 1
    if q.title_code:
        where += f" AND title_code = ${idx} "
        args.append(q.title_code)
        idx += 1
    if q.status is not None:
        where += f" AND p.status = ${idx} "
        args.append(q.status)
        idx += 1

    total = await db.fetchval(sql.PHYSICIAN_COUNT_SELECT + where, *args)

    offset = (q.page - 1) * q.page_size
    list_sql = (
        sql.PHYSICIAN_LIST_SELECT
        + where
        + sql.PHYSICIAN_ORDER
        + f" LIMIT ${idx} OFFSET ${idx + 1}"
    )
    args.extend([q.page_size, offset])
    rows = await db.fetch(list_sql, *args)

    items = [_row_to_physician_out(r) for r in rows]
    return {
        "items": [i.model_dump() for i in items],
        "total": total,
        "page": q.page,
        "page_size": q.page_size,
        "total_pages": (total + q.page_size - 1) // q.page_size if q.page_size else 0,
    }


def _row_to_physician_out(row: Any) -> PhysicianOut:
    return PhysicianOut(
        id=row["id"],
        physician_code=row["physician_code"],
        practitioner_no=row["practitioner_no"],
        name=row["name"],
        gender=row["gender"],
        gender_text=GENDER_MAP.get(row["gender"]),
        birth_date=row.get("birth_date"),
        dept_id=row.get("dept_id"),
        dept_code=row.get("dept_code"),
        dept_name=row.get("dept_name"),
        title_code=row.get("title_code"),
        title_name=row.get("title_name"),
        practice_category=row.get("practice_category"),
        practice_scope=row.get("practice_scope"),
        practice_location=row.get("practice_location"),
        photo_url=row.get("photo_url"),
        status=row.get("physician_status", row.get("status")),
        status_text=STATUS_MAP.get(row.get("physician_status", row.get("status"))),
        hire_date=row.get("hire_date"),
        leave_date=row.get("leave_date"),
        phone=None,  # 列表不返回手机号
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    )


# =====================================================
# 详情
# =====================================================
async def get_physician_detail(physician_id: int) -> PhysicianDetail:
    row = await db.fetchrow(sql.PHYSICIAN_DETAIL, physician_id)
    if row is None:
        raise NotFoundError("医师不存在")

    aes = get_aes()
    phone = None
    if row["phone_encrypted"]:
        try:
            phone = aes.mask_phone(aes.decrypt(row["phone_encrypted"]))
        except Exception:
            phone = "****"

    edu_rows = await db.fetch(sql.EDUCATION_LIST_BY_PHYSICIAN, physician_id)
    education = [
        EducationOut(
            id=r["id"],
            physician_id=r["physician_id"],
            education_level=r["education_level"],
            school=r["school"],
            major=r.get("major"),
            degree=r.get("degree"),
            start_date=r.get("start_date"),
            graduate_date=r.get("graduate_date"),
            is_primary=r["is_primary"],
            created_at=r.get("created_at"),
            updated_at=r.get("updated_at"),
        )
        for r in edu_rows
    ]

    # 今年职称变更次数（ADMIN-022：此前硬编码 0；口径与列表 SQL 一致）
    title_change_count = await db.fetchval(
        """
        SELECT COUNT(*) FROM t_admin_phys_title_log
        WHERE physician_id = $1
          AND YEAR(created_at) = YEAR(CURRENT_DATE)
          AND is_deleted = 0
        """,
        physician_id,
    )

    return PhysicianDetail(
        id=row["id"],
        physician_code=row["physician_code"],
        practitioner_no=row["practitioner_no"],
        name=row["name"],
        gender=row["gender"],
        gender_text=GENDER_MAP.get(row["gender"]),
        birth_date=row.get("birth_date"),
        dept_id=row.get("dept_id"),
        dept_code=row.get("dept_code"),
        dept_name=row.get("dept_name"),
        title_code=row.get("title_code"),
        title_name=row.get("title_name"),
        practice_category=row.get("practice_category"),
        practice_scope=row.get("practice_scope"),
        practice_location=row.get("practice_location"),
        photo_url=row.get("photo_url"),
        status=row["status"],
        status_text=STATUS_MAP.get(row["status"]),
        hire_date=row.get("hire_date"),
        leave_date=row.get("leave_date"),
        phone=phone,
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
        education=education,
        title_change_count_this_year=title_change_count or 0,
    )


# =====================================================
# 创建
# =====================================================
async def create_physician(req: PhysicianCreate, operator_id: int, org_id: int | None = None) -> PhysicianDetail:
    # 唯一性校验
    if await db.fetchval(sql.PHYSICIAN_EXISTS_BY_PRACTITIONER, req.practitioner_no):
        raise ConflictError(f"执业证号已存在: {req.practitioner_no}")

    # 工号
    if req.physician_code:
        if await db.fetchval(sql.PHYSICIAN_EXISTS_BY_CODE, req.physician_code):
            raise ConflictError(f"工号已存在: {req.physician_code}")
        code = req.physician_code
    else:
        code = await db.fetchval(sql.PHYSICIAN_GENERATE_CODE)

    # 科室存在性
    dept_exists = await db.fetchval(
        "SELECT id FROM `public`.`department` WHERE id = $1 AND is_deleted = 0", req.dept_id
    )
    if not dept_exists:
        raise ValidationError("科室不存在")

    aes = get_aes()
    phone_enc = aes.encrypt(req.phone) if req.phone else None
    id_card_enc = aes.encrypt(req.id_card) if req.id_card else None

    # 事务：创建医师 + 教育经历 + 注入审计上下文
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "t_admin_physician")
        physician_id = await conn.insert(
            sql.PHYSICIAN_INSERT,
            code,
            req.practitioner_no,
            req.name,
            req.gender,
            req.birth_date,
            id_card_enc,
            phone_enc,
            req.dept_id,
            req.title_code,
            req.title_name,
            req.practice_category,
            req.practice_scope,
            req.practice_location,
            req.photo_url,
            1,  # status 在职
            req.hire_date,
            operator_id,  # created_by
            operator_id,  # updated_by（创建时与 created_by 一致）
            org_id,  # 归属创建人所在机构（ADMIN-002：此前误传 operator_id，把 user_id 写进了 org_id）
        )
        # 写入教育经历
        if req.education:
            for edu in req.education:
                await conn.execute(
                    sql.EDUCATION_INSERT,
                    physician_id,
                    edu.education_level,
                    edu.school,
                    edu.major,
                    edu.degree,
                    edu.start_date,
                    edu.graduate_date,
                    edu.is_primary,
                )

    logger.info(
        "医师创建: id=%s code=%s operator=%s org=%s", physician_id, code, operator_id, org_id
    )
    return await get_physician_detail(physician_id)


# =====================================================
# 更新
# =====================================================
async def update_physician(
    physician_id: int, req: PhysicianUpdate, operator_id: int
) -> PhysicianDetail:
    exists = await db.fetchval(
        "SELECT id FROM t_admin_physician WHERE id = $1 AND is_deleted = 0", physician_id
    )
    if not exists:
        raise NotFoundError("医师不存在")

    fields: list[str] = []
    args: list[Any] = []
    idx = 1
    aes = get_aes()

    field_map = {
        "name": req.name,
        "gender": req.gender,
        "birth_date": req.birth_date,
        "dept_id": req.dept_id,
        "title_code": req.title_code,
        "title_name": req.title_name,
        "practice_category": req.practice_category,
        "practice_scope": req.practice_scope,
        "practice_location": req.practice_location,
        "photo_url": req.photo_url,
        "hire_date": req.hire_date,
    }
    for fname, val in field_map.items():
        if val is not None:
            fields.append(f"{fname} = ${idx}")
            args.append(val)
            idx += 1
    if req.phone is not None:
        fields.append(f"phone_encrypted = ${idx}")
        args.append(aes.encrypt(req.phone))
        idx += 1
    if req.id_card is not None:
        fields.append(f"id_card_encrypted = ${idx}")
        args.append(aes.encrypt(req.id_card))
        idx += 1

    if fields:
        args.extend([operator_id, physician_id])
        sql_text = (
            f"UPDATE t_admin_physician SET {', '.join(fields)}, updated_at = NOW(), "
            f"updated_by = ${idx} WHERE id = ${idx + 1} AND is_deleted = 0"
        )
        async with db.transaction() as conn:
            await db.set_user_context(conn, operator_id, None, "t_admin_physician")
            result = await conn.execute(sql_text, *args)
        if result == "UPDATE 0":
            raise NotFoundError("医师不存在")

    return await get_physician_detail(physician_id)


# =====================================================
# 状态变更
# =====================================================
async def change_physician_status(
    physician_id: int, req: PhysicianStatusChange, operator_id: int
) -> None:
    # 状态机校验（ADMIN-012）：此前唯一禁转（离职→在职）在存储过程内 SIGNAL 穿透成 500；
    # 先在服务层给出 422 业务提示，再调用函数执行落库。
    row = await db.fetchrow(
        "SELECT id, status FROM t_admin_physician WHERE id = $1 AND is_deleted = 0",
        physician_id,
    )
    if not row:
        raise NotFoundError("医师不存在")
    if row["status"] == 2 and req.new_status == 1:
        raise ValidationError("离职医师不可直接变更为在职，请先通过复职流程办理")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "t_admin_physician")
        result = await conn.fetchval(
            sql.PHYSICIAN_CHANGE_STATUS,
            physician_id,
            req.new_status,
            operator_id,
            req.reason,
        )
    if not result:
        raise ValidationError("状态变更失败")

    # 离职联动：批量吊销该医师全部有效资质（与 credential_service.revoke 口径一致 status 1→3）
    if req.new_status == 2:
        from . import credential_service
        affected = await credential_service.batch_revoke_by_physician(
            physician_id, req.reason or "医师离职，资质自动吊销", operator_id
        )
        logger.info("医师离职资质吊销_link: physician_id=%s revoked=%s", physician_id, affected)

    logger.info(
        "医师状态变更: id=%s new_status=%s operator=%s",
        physician_id, req.new_status, operator_id,
    )


# =====================================================
# 删除（软删除）
# =====================================================
async def delete_physician(physician_id: int, operator_id: int) -> None:
    result = await db.execute(
        sql.PHYSICIAN_SOFT_DELETE, physician_id, operator_id
    )
    if result == "UPDATE 0":
        raise NotFoundError("医师不存在")


# =====================================================
# 职称变更申请
# =====================================================
async def create_title_change(
    physician_id: int, req: TitleChangeCreate, operator_id: int
) -> int:
    """提交职称变更申请（status=0 待审核）。"""
    # 查询医师是否存在及当前职称
    row = await db.fetchrow(
        "SELECT id, title_code, title_name FROM t_admin_physician WHERE id = $1 AND is_deleted = 0",
        physician_id,
    )
    if not row:
        raise NotFoundError("医师不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "t_admin_phys_title_log")
        log_id = await conn.insert(
            title_log_sql.TITLE_LOG_INSERT,
            physician_id,
            row["title_code"],
            row["title_name"],
            req.new_title_code,
            req.new_title_name,
            req.change_reason,
        )
    return log_id


# =====================================================
# 教育经历
# =====================================================
async def add_education(
    physician_id: int, req: EducationCreate, operator_id: int
) -> int:
    exists = await db.fetchval(
        "SELECT id FROM t_admin_physician WHERE id = $1 AND is_deleted = 0", physician_id
    )
    if not exists:
        raise NotFoundError("医师不存在")
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "t_admin_physician")
        edu_id = await conn.insert(
            sql.EDUCATION_INSERT,
            physician_id,
            req.education_level,
            req.school,
            req.major,
            req.degree,
            req.start_date,
            req.graduate_date,
            req.is_primary,
        )
    return edu_id


async def update_education(
    physician_id: int, edu_id: int, req: EducationUpdate, operator_id: int
) -> None:
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "t_admin_physician")
        result = await conn.execute(
            sql.EDUCATION_UPDATE,
            edu_id,
            req.education_level,
            req.school,
            req.major,
            req.degree,
            req.start_date,
            req.graduate_date,
            req.is_primary,
            physician_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("教育经历不存在")


async def delete_education(physician_id: int, edu_id: int, operator_id: int) -> None:
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "t_admin_physician")
        result = await conn.execute(
            sql.EDUCATION_SOFT_DELETE, edu_id, physician_id
        )
    if result == "UPDATE 0":
        raise NotFoundError("教育经历不存在")


# =====================================================
# Excel 导入导出
# =====================================================
EXCEL_HEADERS = [
    "工号", "执业证号", "姓名", "性别(1男2女)", "出生日期",
    "科室ID", "职称代码", "职称名称", "执业范围", "入职日期",
]


async def export_physicians(q: PhysicianListQuery, org_id: int | None = None) -> bytes:
    """导出当前筛选结果到 Excel。"""
    where = ""
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (p.org_id = ${idx} OR p.org_id IS NULL) "
        args.append(org_id)
        idx += 1
    if q.keyword:
        where += f" AND (name LIKE ${idx} OR physician_code LIKE ${idx} OR practitioner_no LIKE ${idx}) "
        args.append(f"%{q.keyword}%")
        idx += 1
    if q.dept_id is not None:
        where += f" AND dept_id = ${idx} "
        args.append(q.dept_id)
        idx += 1
    if q.title_code:
        where += f" AND title_code = ${idx} "
        args.append(q.title_code)
        idx += 1
    if q.status is not None:
        where += f" AND p.status = ${idx} "
        args.append(q.status)
        idx += 1

    rows = await db.fetch(sql.PHYSICIAN_EXPORT_SELECT + where + sql.PHYSICIAN_EXPORT_LIMIT, *args)

    wb = Workbook()
    ws = wb.active
    ws.title = "医师档案"
    ws.append(["工号", "执业证号", "姓名", "性别", "科室",
              "职称代码", "职称名称", "执业类别", "执业范围", "执业地点",
              "状态", "入职日期", "离职日期"])
    for r in rows:
        ws.append([
            r["physician_code"], r["practitioner_no"], r["name"],
            GENDER_MAP.get(r["gender"], ""),
            r["dept_name"] or "",
            r["title_code"] or "", r["title_name"] or "",
            r["practice_category"] or "", r["practice_scope"] or "",
            r["practice_location"] or "",
            STATUS_MAP.get(r["physician_status"], ""),
            r["hire_date"].isoformat() if r["hire_date"] else "",
            r["leave_date"].isoformat() if r["leave_date"] else "",
        ])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def import_physicians(
    file_bytes: bytes, operator_id: int
) -> dict:
    """Excel 批量导入。返回 {total, success, failed, errors}。"""
    wb = load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    total = len(rows)
    success = 0
    errors: list[dict] = []

    aes = get_aes()
    for i, row in enumerate(rows, start=2):
        try:
            if not row or not row[0]:
                continue
            # 字段顺序：工号/执业证号/姓名/性别/出生日期/科室ID/职称代码/职称名称/执业范围/入职日期
            practitioner_no = str(row[1]).strip() if row[1] else None
            name = str(row[2]).strip() if row[2] else None
            if not practitioner_no or not name:
                errors.append({"row": i, "error": "执业证号或姓名为空"})
                continue

            # 唯一性校验
            if await db.fetchval(sql.PHYSICIAN_EXISTS_BY_PRACTITIONER, practitioner_no):
                errors.append({"row": i, "error": f"执业证号已存在: {practitioner_no}"})
                continue

            # 工号自动生成（忽略 Excel 中的工号列）
            code = await db.fetchval(sql.PHYSICIAN_GENERATE_CODE)

            dept_id = int(row[5]) if row[5] else None
            gender = int(row[3]) if row[3] else 1
            birth_date = _parse_date(row[4])
            hire_date = _parse_date(row[9]) or date.today()

            async with db.transaction() as conn:
                await db.set_user_context(conn, operator_id, None, "t_admin_physician")
                await conn.execute(
                    """
                    INSERT INTO t_admin_physician (
                        physician_code, practitioner_no, name, gender, birth_date,
                        dept_id, title_code, title_name, practice_scope,
                        status, hire_date, created_by, updated_by
                    ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)
                    """,
                    code, practitioner_no, name, gender, birth_date,
                    dept_id, str(row[6]) if row[6] else None,
                    str(row[7]) if row[7] else None,
                    str(row[8]) if row[8] else None,
                    1,  # status 在职
                    hire_date,
                    operator_id,  # created_by
                    operator_id,  # updated_by
                )
            success += 1
        except Exception as e:
            errors.append({"row": i, "error": str(e)})

    return {"total": total, "success": success, "failed": total - success, "errors": errors}


def _parse_date(val: Any) -> Optional[date]:
    if val is None:
        return None
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        try:
            return date.fromisoformat(val.strip())
        except Exception:
            return None
    return None
