"""bern-drg 消费跑批 SQL（读 datafront.ods_* → 写 drg 自己库表）。

契约部分（df_consume_task/df_batch）与 data-front 服务共享表结构；
业务部分为本服务私有，SQL 全部集中在此文件（项目纪律）。
"""
from __future__ import annotations

# ---------- 调度契约（datafront 两张 task 表 + 批次表） ----------


async def my_tasks(db, service: str):
    return await db.fetch(
        """
        SELECT id, task_code, task_name, cron_expr, enabled, depends_on_task_code
        FROM datafront.df_consume_task
        WHERE consumer_service = $1
        ORDER BY id
        """,
        service,
    )


async def claim_triggered(db, service: str):
    """认领界面手动触发（trigger_requested 置零并返回任务）。"""
    async with db.transaction() as conn:
        rows = await conn.fetch(
            """
            SELECT id, task_code FROM datafront.df_consume_task
            WHERE consumer_service=$1 AND enabled=1 AND trigger_requested=1
            FOR UPDATE SKIP LOCKED
            """,
            service,
        )
        if rows:
            ids = [r["id"] for r in rows]
            ph = ", ".join(f"${i+1}" for i in range(len(ids)))
            await conn.execute(
                f"UPDATE datafront.df_consume_task "
                f"SET trigger_requested=0, updated_at=NOW(), version=version+1 "
                f"WHERE id IN ({ph})",
                *ids,
            )
        return rows


async def depends_ok(db, sync_task_code: str) -> bool:
    """依赖检查：同步任务当日成功才允许跑。"""
    row = await db.fetchrow(
        """
        SELECT last_status, last_run_at FROM datafront.df_sync_task
        WHERE task_code=$1
        """,
        sync_task_code,
    )
    return bool(
        row
        and row["last_status"] == "success"
        and row["last_run_at"] is not None
        and row["last_run_at"].date().isoformat() == _today()
    )


def _today():
    from datetime import date

    return date.today().isoformat()


async def create_batch(db, *, task_id: int, trigger_type: str):
    new_id = await db.insert(
        """
        INSERT INTO datafront.df_batch (task_type, task_id, trigger_type)
        VALUES ('consume', $1, $2)
        """,
        task_id, trigger_type,
    )
    return {"id": new_id}


async def finish_batch(db, *, batch_id, status, rows, duration_ms, error):
    await db.execute(
        """
        UPDATE datafront.df_batch
        SET finished_at=now(), status=$2, rows_scanned=$3, rows_upserted=$3,
            duration_ms=$4, error_summary=$5
        WHERE id=$1
        """,
        batch_id, status, rows, duration_ms, (error or "")[:2000],
    )


async def report_status(db, *, task_code, status, message, rows, duration_ms):
    await db.execute(
        """
        UPDATE datafront.df_consume_task
        SET last_run_at=now(), last_status=$2, last_message=$3,
            rows_processed=$4, duration_ms=$5, version=version+1, updated_at=now()
        WHERE task_code=$1
        """,
        task_code, status, (message or "")[:500], rows, duration_ms,
    )


# ---------- 本服务状态水位 ----------


async def get_state(db, task_code: str):
    return await db.fetchrow(
        "SELECT watermark_value, rows_processed FROM drg.t_drg_consume_state "
        "WHERE task_code=$1",
        task_code,
    )


async def set_state(db, *, task_code, watermark, rows_total):
    await db.execute(
        """
        INSERT INTO drg.t_drg_consume_state (task_code, watermark_value, rows_processed)
        VALUES ($1, $2, $3)
        ON DUPLICATE KEY UPDATE
            watermark_value=VALUES(watermark_value), rows_processed=VALUES(rows_processed),
            updated_at=NOW()
        """,
        task_code, watermark, rows_total,
    )


# ---------- 业务跑批：drg_case_batch（ods_ba → t_drg_mr 核心字段） ----------

# 首批核心字段映射（t_drg_mr 中文列 ↔ ods_ba 源列），列集以 information_schema 实际存在为准动态收敛
MR_COLUMN_MAP: dict[str, str] = {
    "组织机构代码": "jgbm",
    "医疗机构名称": "ybjg",
    "病案号": "bah",
    "住院次数": "zycs",
    "入院时间": "rysj",
    "出院时间": "cysj",
    "健康卡号": "jkkh",
    "医疗付费方式": "ylfkfs",
    "姓名": "xm",
    "性别": "xb",
    "出生日期": "csrq",
    "年龄（岁）": "nl",
    "国籍": "gj",
    "婚姻": "hy",
    "职业": "zy",
    "民族": "mz",
    "证件类别": "zjlb",
    "籍贯省（自治区、直辖市）": "gg_sheng",
    "户口地址": "hkdz",
    "户口地址邮政编码": "yb2",
    "现住址": "xzz",
    "现住址电话": "dh",
    "现住址邮政编码": "yb1",
    "工作单位及地址": "gzdwjdz",
    "工作单位电话": "dwdh",
    "工作单位邮政编码": "yb3",
    "联系人姓名": "lxrxm",
    "联系人关系": "gx",
    "联系人地址": "dz",
    "联系人电话": "dh2",
    "是否为日间手术": "sfrjss",
    "入院途径": "rytj",
    "入院科别": "rykb",
    "入院病房": "rybfmc",
    "转科科别": "zkkb",
    "出院科别": "cykb",
    "出院病房": "cybfmc",
    "实际住院（天）": "sjzyts",
    "门（急）诊诊断编码": "mzzdkb",
    "入院时情况": "rysqk",
    "入院诊断编码": "ry_zdbm",
    "入院诊断名称": "ry_zdmc",
    "离院方式": "lyfs",
    # ---- 二批映射补齐（2026-10-29）：医师/护理/质控/再住院计划等，源列以 ods_ba 实际列集为准。
    #      出院诊断/手术/费用明细在本批接口视图（ods_ba 217 列）中不存在，仍在 t_drg_diag/
    #      t_drg_oper/t_drg_fee 子表专用接口（CMS_V_ZD/SS/FY）范围，后续版本随子表接入补齐。
    "病案质量": "bazl",
    "科主任编码": "kzr_bh",
    "科主任": "kzr",
    "主（副主）任医师编码": "zrys_bh",
    "主（副主）任医师": "zrys",
    "主治医师编码": "zzys_bh",
    "主治医师": "zzys",
    "住院医师编码": "zyys_bh",
    "住院医师": "zyys",
    "责任护士编码": "zrhs_bh",
    "责任护士": "zrhs",
    "进修医师": "jxys",
    "实习医师": "sxys",
    "编码员": "bmy",
    "质控医师": "zkys",
    "质控护师": "zkhs",
    "质控日期": "zkrq",
    "特级护理天数": "tjhlts",
    "一级护理天数": "yjhlts",
    "二级护理天数": "ejhlts",
    "三级护理天数": "sjhlts",
    "入院后确诊日期": "qzrq",
    "有无药物过敏": "ywgm",
    "过敏药物名称": "gmyw",
    "新生儿出生体重（克）": "xsecstz",
    "新生儿出生体重（克）2": "xsecstz2",
    "新生儿出生体重（克）3": "xsecstz3",
    "新生儿出生体重（克）4": "xsecstz4",
    "新生儿出生体重（克）5": "xsecstz5",
    "新生儿入院体重（克）": "xserytz",
    "是否有出院31日内再住院计划": "sfzzjhs",
    "出院31天再住院计划目的": "zzjhcszj",
    "医嘱转院社区或乡镇卫生院名称": "yzzy_yljg",
}


async def mr_columns(db) -> set[str]:
    """t_drg_mr 实际列集（动态收敛映射，防 baseline 列名漂移）。"""
    rows = await db.fetch(
        """
        SELECT column_name AS attname FROM information_schema.columns
        WHERE table_schema='drg' AND table_name='t_drg_mr'
        """
    )
    return {r["attname"] for r in rows}


async def fetch_ba_increment(
    db, cols_sql: str, watermark: str | None, last_id: int = 0, limit: int = 2000,
):
    """拉取 ods_ba 增量。

    P1-1：游标用 (synced_at, _id) 二元组——严格 `>` 会丢同秒跨分页边界的行
    （ods 批量 ETL 同秒落库常见），改为
    `(synced_at > $1 OR (synced_at = $1 AND _id > $2)) ORDER BY synced_at, _id`。
    """
    return await db.fetch(
        f"""
        SELECT synced_at, _id, bah, {cols_sql} FROM datafront.ods_ba
        WHERE org_id=1 AND is_revoked=0
          AND (synced_at > $1 OR (synced_at = $1 AND _id > $2))
        ORDER BY synced_at, _id LIMIT {int(limit)}
        """,
        watermark or '1970-01-01',
        int(last_id or 0),
    )


async def replace_mr_row(
    db, zh_cols: list[str], values: list, bah: str, zycs,
):
    """整行替换：按（病案号, 住院次数）delete+insert 保证幂等，删除与插入同一事务。

    P0-1 修复：删除键必须与业务身份一致——此前 values[0] 是组织机构代码
    （MR_COLUMN_MAP 首键），被误当病案号匹配导致幂等替换失效、重复跑批即翻倍。
    住院次数可能为空：两侧 COALESCE(住院次数,-1) 兜底，NULL 与 NULL 互相匹配，
    避免删除条件退化为"只匹配病案号"。
    """
    quoted = ", ".join(f"`{c}`" for c in zh_cols)
    # INSERT 与 DELETE 是两条独立语句，占位符各自从 $1 起编（$1/$2 只属于 DELETE 的删除键）
    ph = ", ".join(f"${i+1}" for i in range(len(zh_cols)))
    async with db.transaction() as conn:
        await conn.execute(
            'DELETE FROM drg.t_drg_mr '
            'WHERE `病案号`=$1 AND COALESCE(`住院次数`,-1)=COALESCE($2,-1) '
            'AND COALESCE(is_deleted,0)=0',
            bah, zycs,
        )
        await conn.execute(
            f'INSERT INTO drg.t_drg_mr ({quoted}) VALUES ({ph})',
            *values,
        )


# ---------- 业务跑批：drg_dict_batch（ods_dict_dept/ods_dip_case → 字典） ----------


async def upsert_dept_dict(db) -> int:
    return await db.execute(
        """
        INSERT INTO drg.t_drg_dept_dict (dept_code, dept_name, dept_category, source_note)
        SELECT ksdm, COALESCE(NULLIF(kscode_v,''), ksdm), '临床', 'data-front:DICT_DEPT'
        FROM datafront.ods_dict_dept
        WHERE org_id=1 AND ksdm IS NOT NULL
        ON DUPLICATE KEY UPDATE
            dept_name=VALUES(dept_name), source_note=VALUES(source_note),
            updated_at=NOW(), is_deleted=0
        """
    )


async def upsert_drg_main(db) -> int:
    """DIP 病组目录（ods_dip_case 的 drgdm/drgmc 去重后补录 t_drg_main）。

    依赖迁移 V5__alter_t_drg_main_record_id.sql：record_id 放宽为 NULL。
    目录补录场景本就无病案，INSERT 不提供 record_id；未跑 V5 前本语句
    在 STRICT 模式必报 1364。
    """
    return await db.execute(
        """
        INSERT INTO drg.t_drg_main (drg_code, drg_name)
        SELECT DISTINCT d.drgdm, d.drgmc FROM datafront.ods_dip_case d
        WHERE d.org_id=1 AND d.drgdm IS NOT NULL AND d.drgmc IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM drg.t_drg_main m WHERE m.drg_code=d.drgdm)
        """
    )
