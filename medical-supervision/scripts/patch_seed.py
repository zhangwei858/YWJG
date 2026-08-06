#!/usr/bin/env python3
"""patch_seed.py — 为8大业务模块补充演示数据。

设计稿: .claude/tasks/design/task-008-design.md

不删除、不覆盖现有数据，仅 INSERT 新记录或 UPDATE 空字段。
"""

import sys
import asyncio
from datetime import datetime, timedelta, date
import random
import json

sys.path.insert(0, '/Users/aden/PycharmProjects/aden-zw/Claudezw/YWJG/medical-supervision/services/backend')

from src.database import db

# ─────────────────────────────────────────────────────────────────────────────
# 常量
# ─────────────────────────────────────────────────────────────────────────────
NOW = datetime.now()
TODAY = NOW.date()
DOC_NAMES = [
    '张伟', '王芳', '李娜', '刘洋', '陈静', '杨敏', '赵磊', '黄丽',
    '周杰', '吴婷', '郑浩', '孙燕', '马超', '朱丽', '胡军', '林雪',
]
DEPT_CODES = ['DEPT001001', 'DEPT001002', 'DEPT001003', 'DEPT002001', 'DEPT002002']
SUGGESTION_ISSUES = [
    '交接班记录不完整', '三级查房记录不规范', '疑难病例讨论记录缺失',
    '抗菌药物使用不合理', '病历书写不及时', '知情同意书签署不完整',
    '手术安全核查漏项', '处方点评不合格',
]
SUGGESTION_REMEDIES = [
    '已重新组织学习，完善交接班流程', '已安排专项培训，统一查房记录格式',
    '已补充讨论记录，规范疑难病例讨论流程',
    '已重新评估用药方案，加强处方点评',
    '已整改病历书写不及时问题，落实责任医师',
    '已完善知情同意书签署流程', '已补充手术安全核查项目',
    '已重新学习处方管理办法',
]
VIRTUE_DESCRIPT = [
    '收到患者锦旗表扬，医术精湛、服务周到',
    '收到患者感谢信，对医师服务态度高度认可',
    '拒收患者红包，坚守医德底线',
    '获医院年度医德医风先进个人表彰',
    '连续三年收到患者锦旗表扬',
    '主动放弃休假，全力抢救危重患者',
    '为贫困患者垫付医疗费用',
    '荣获患者最满意医师称号',
    '疫情期间坚守一线，表现突出',
    '热心公益，多次参与义诊活动',
]
INCIDENT_DESC = [
    '患者用药后出现过敏反应', '手术部位错误标记', '住院患者跌倒',
    '压疮分期评估不准确', '输血反应', '医疗设备故障',
    '标本送检延误', '出院带药交代不清',
]
ROOT_CAUSES = [
    '操作不规范，未严格执行查对制度',
    '培训不到位，新入职人员操作不熟练',
    '流程缺陷，环节衔接不畅',
    '沟通不畅，信息传递失实',
    '设备老化，维护不及时',
]
RECTIFICATION_PLANS = [
    '加强培训，完善流程，定期考核',
    '建立双人核对制度，强化责任意识',
    '优化流程，明确各环节责任人',
    '完善设备巡检制度，提前更换老旧设备',
]
POLICY_CONTENTS = [
    '明确急诊分诊标准、诊疗流程，规范急诊科工作秩序，确保急危重症患者得到及时救治。',
    '规范护理记录、交接班记录书写要求，统一护理文书格式，提高护理记录质量。',
    '建立医院感染监测预警机制，规范感染病例报告流程，加强重点科室感染控制。',
    '规范危急值报告流程和时限，明确报告责任人和接收人，确保危急值信息及时传递。',
    '加强麻醉药品全程管理，规范处方权授予、药品储存和使用情况监测。',
]


# ─────────────────────────────────────────────────────────────────────────────
# 获取外键引用
# ─────────────────────────────────────────────────────────────────────────────
async def get_refs():
    """获取必要的 FK 引用列表。"""
    phys_rows = await db.fetch("SELECT id, physician_code FROM physician WHERE is_deleted = 0")
    phys_ids = [r['id'] for r in phys_rows]
    phys_codes = {r['id']: r['physician_code'] for r in phys_rows}

    dept_rows = await db.fetch("SELECT id, dept_code FROM department WHERE is_deleted = 0")
    dept_ids = [r['id'] for r in dept_rows]

    user_rows = await db.fetch("SELECT id FROM sys_user WHERE is_deleted = 0")
    user_ids = [r['id'] for r in user_rows]

    plan_rows = await db.fetch("SELECT id FROM supervision_plan WHERE is_deleted = 0")
    plan_ids = [r['id'] for r in plan_rows]

    # 查询各模块现有记录
    surgery_rows = await db.fetch("SELECT id, physician_id FROM surgery_report WHERE is_deleted = 0")
    consultation_rows = await db.fetch("SELECT id, status FROM consultation WHERE is_deleted = 0")
    virtue_rows = await db.fetch("SELECT id, event_type FROM virtue_log WHERE is_deleted = 0")
    notice_rows = await db.fetch("SELECT id, status FROM notice WHERE is_deleted = 0")
    super_rows = await db.fetch("SELECT id, status FROM supervision_record WHERE is_deleted = 0")
    incident_rows = await db.fetch("SELECT id, status FROM incident_report WHERE is_deleted = 0")

    return {
        'phys_ids': phys_ids,
        'phys_codes': phys_codes,
        'dept_ids': dept_ids,
        'user_ids': user_ids,
        'plan_ids': plan_ids,
        'surgery_rows': surgery_rows,
        'consultation_rows': consultation_rows,
        'virtue_rows': virtue_rows,
        'notice_rows': notice_rows,
        'super_rows': super_rows,
        'incident_rows': incident_rows,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 1. 重大手术 — 补充5条，覆盖不同级别和状态，填充 anesthesiologist_id
# ─────────────────────────────────────────────────────────────────────────────
async def patch_surgery(refs):
    phys_ids = refs['phys_ids']
    dept_ids = refs['dept_ids']
    user_ids = refs['user_ids']

    surgeries = [
        # (surgery_name, level, reason, status, assistant_count)
        ('胸腔镜肺楔形切除术', 2, '肺部占位性病变，待进一步明确诊断', 0),
        ('腹腔镜阑尾切除术', 2, '急性阑尾炎，保守治疗无效', 1),
        ('脾破裂修补术', 3, '外伤致脾破裂，急诊手术', 3),
        ('胰十二指肠切除术', 4, '胰头恶性肿瘤，根治性切除', 1),
        ('关节镜下半月板修补术', 2, '膝关节损伤，半月板撕裂', 0),
    ]

    inserted = 0
    for i, (name, level, reason, status) in enumerate(surgeries):
        report_no = f"SR-{TODAY.strftime('%Y%m%d')}-{1000 + inserted}"
        surgery_date = TODAY + timedelta(days=random.randint(1, 7))
        await db.execute(
            "INSERT INTO surgery_report "
            "(report_no, physician_id, dept_id, surgery_name, surgery_level, "
            "surgery_date, anesthesiologist_id, report_reason, status, approved_by, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11) ON CONFLICT DO NOTHING",
            report_no,
            random.choice(phys_ids), random.choice(dept_ids),
            name, level, surgery_date,
            random.choice(phys_ids),  # anesthesiologist_id
            reason, status,
            user_ids[1] if len(user_ids) > 1 else user_ids[0],
            user_ids[0] if user_ids else 1,
        )
        inserted += 1

    await db.execute(
        "UPDATE surgery_report SET anesthesiologist_id = $1, updated_at = NOW() "
        "WHERE anesthesiologist_id IS NULL AND is_deleted = 0",
        random.choice(phys_ids),
    )
    print(f"  ✓ 重大手术: 补充 {inserted} 条，修复 anesthesiologist_id NULL 记录")
    return inserted


# ─────────────────────────────────────────────────────────────────────────────
# 2. 制度文档 — 补充5条，覆盖不同类别
# ─────────────────────────────────────────────────────────────────────────────
async def patch_policies(refs):
    user_ids = refs['user_ids']

    policies = [
        ('POL008', '急诊科', '急诊诊疗流程规范', 'v1.0'),
        ('POL009', '护理部', '护理文书书写规范', 'v2.0'),
        ('POL010', '感染控制', '医院感染防控管理制度', 'v1.3'),
        ('POL011', '医务科', '危急值报告管理制度', 'v1.1'),
        ('POL012', '药剂科', '麻醉药品和精神药品管理制度', 'v2.0'),
    ]

    inserted = 0
    for code, category, title, version in policies:
        await db.execute(
            "INSERT INTO policy_doc "
            "(doc_code, category, title, version, content, publish_date, is_active, publisher_id, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) ON CONFLICT DO NOTHING",
            code, category, title, version,
            f'{category}制度：{title}，旨在规范{category}相关业务操作...',
            TODAY, 1, user_ids[0] if user_ids else 1, user_ids[0] if user_ids else 1,
        )
        inserted += 1
    print(f"  ✓ 制度文档: 补充 {inserted} 条")
    return inserted


# ─────────────────────────────────────────────────────────────────────────────
# 3. 排班管理 — 补充10条，覆盖 shift_type 和 substitute_id
# ─────────────────────────────────────────────────────────────────────────────
async def patch_schedule(refs):
    phys_ids = refs['phys_ids']
    dept_ids = refs['dept_ids']

    inserted = 0
    # 确保 morning/afternoon/night 各至少3条
    shift_cycle = ['morning', 'afternoon', 'night', 'morning', 'afternoon', 'night',
                   'morning', 'afternoon', 'night', 'oncall']
    # 部分记录设置调班（status=2 替班, substitute_id 非空）
    for i in range(10):
        phys_id = random.choice(phys_ids)
        dept_id = random.choice(dept_ids)
        sched_date = TODAY + timedelta(days=i + 7)  # 未来两周
        shift_type = shift_cycle[i]
        # 第3、7条设为调班（status=2 替班）
        status = 2 if i in (2, 6) else 1
        substitute_id = random.choice([p for p in phys_ids if p != phys_id]) if status == 2 else None
        remark = '替班' if status == 2 else ''
        await db.execute(
            "INSERT INTO schedule (physician_id, dept_id, schedule_date, shift_type, status, substitute_id, remark) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7) ON CONFLICT DO NOTHING",
            phys_id, dept_id, sched_date, shift_type, status, substitute_id, remark,
        )
        inserted += 1
    print(f"  ✓ 排班管理: 补充 {inserted} 条")
    return inserted


# ─────────────────────────────────────────────────────────────────────────────
# 4. 医德医风 — 补充5条，覆盖4种 event_type 各至少3条
# ─────────────────────────────────────────────────────────────────────────────
async def patch_virtue(refs):
    phys_ids = refs['phys_ids']
    dept_ids = refs['dept_ids']
    user_ids = refs['user_ids']

    # 先统计现有 event_type 分布
    existing = refs['virtue_rows']
    existing_types = {}
    for r in existing:
        t = r['event_type']
        existing_types[t] = existing_types.get(t, 0) + 1

    target_types = ['banner', 'thank_letter', 'refuse_red_envelope', 'commendation']
    # 确保每种至少补 3 - 现有数量 条
    patch_count_per_type = [max(0, 3 - existing_types.get(t, 0)) for t in target_types]
    # 取最大值保证每种都达标
    max_patch = max(patch_count_per_type) if patch_count_per_type else 3

    inserted = 0
    types_to_insert = []
    for t in target_types:
        need = max(0, 3 - existing_types.get(t, 0))
        for _ in range(need):
            types_to_insert.append(t)

    # 再补充一些确保多样性
    while len(types_to_insert) < 5:
        types_to_insert.append(random.choice(target_types))

    for i, event_type in enumerate(types_to_insert):
        event_date = TODAY - timedelta(days=random.randint(1, 365))
        file_path = f"/uploads/virtue/{event_type}_{i+1}.jpg" if i % 2 == 0 else None
        await db.execute(
            "INSERT INTO virtue_log "
            "(physician_id, dept_id, event_type, event_date, description, file_path, reported_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7) ON CONFLICT DO NOTHING",
            random.choice(phys_ids), random.choice(dept_ids),
            event_type, event_date,
            random.choice(VIRTUE_DESCRIPT), file_path,
            random.choice(user_ids) if user_ids else 1,
        )
        inserted += 1
    print(f"  ✓ 医德医风: 补充 {inserted} 条")
    return inserted


# ─────────────────────────────────────────────────────────────────────────────
# 5. 会诊管理 — 填充已完成的 consult_opinion，新增2条
# ─────────────────────────────────────────────────────────────────────────────
async def patch_consultation(refs):
    phys_ids = refs['phys_ids']
    dept_ids = refs['dept_ids']
    user_ids = refs['user_ids']
    existing = refs['consultation_rows']

    # 更新已完成的会诊，填充 consult_opinion
    updated = 0
    for r in existing:
        if r['status'] == 3 and not await _has_consult_opinion(r['id']):
            await db.execute(
                "UPDATE consultation SET consult_opinion = $1, updated_at = NOW() WHERE id = $2",
                f'建议：{random.choice(["继续观察", "转科治疗", "进一步检查", "调整治疗方案"])}，详细意见已记录。',
                r['id'],
            )
            updated += 1

    # 新增2条
    inserted = 0
    for i in range(2):
        consult_no = f"CON-{TODAY.strftime('%Y%m%d')}-{2000 + inserted}"
        await db.execute(
            "INSERT INTO consultation "
            "(consult_no, type, apply_dept_id, applicant_id, target_dept_id, target_physician_id, "
            " consult_reason, consult_type, required_time, status, sms_notified, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12) ON CONFLICT DO NOTHING",
            consult_no,
            random.choice(['internal', 'external', 'multidisciplinary']),
            random.choice(dept_ids), random.choice(user_ids) if user_ids else 1,
            random.choice(dept_ids), random.choice(phys_ids) if phys_ids else 1,
            f'会诊请求{i+1}: 患者病情复杂，需要{("多学科协作" if i == 0 else "专科会诊")}',
            random.choice(['普通会诊', '紧急会诊', '多学科会诊']),
            NOW + timedelta(hours=random.randint(1, 48)), random.randint(0, 3),
            random.choice([0, 1]), random.choice(user_ids) if user_ids else 1,
        )
        inserted += 1
    print(f"  ✓ 会诊管理: 更新 {updated} 条，补充 {inserted} 条")
    return updated + inserted


async def _has_consult_opinion(consult_id):
    row = await db.fetchrow("SELECT consult_opinion FROM consultation WHERE id = $1", consult_id)
    return bool(row and row['consult_opinion'])


# ─────────────────────────────────────────────────────────────────────────────
# 6. 通知公告 — 新增2条近期通知，填充 target_dept_ids / target_role_codes
# ─────────────────────────────────────────────────────────────────────────────
async def patch_notice(refs):
    user_ids = refs['user_ids']

    notices = [
        ('关于开展2026年度第三季度医疗质量检查的通知', 'urgent', 'department'),
        ('关于调整医师值班安排的通知', 'general', 'all'),
    ]

    inserted = 0
    for title, notice_type, target_scope in notices:
        target_dept_ids = json.dumps([random.randint(1, 12)]) if target_scope == 'department' else None
        target_role_codes = json.dumps(['med_admin', 'dept_head']) if target_scope == 'department' else None
        await db.execute(
            "INSERT INTO notice "
            "(title, content, notice_type, target_scope, target_dept_ids, target_role_codes, "
            " publisher_id, published_at, status, expire_date, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11) ON CONFLICT DO NOTHING",
            title, f'这是关于{title}的详细内容，请各相关部门认真执行...',
            notice_type, target_scope, target_dept_ids, target_role_codes,
            user_ids[0] if user_ids else 1,
            NOW - timedelta(days=random.randint(0, 3)), 2,  # status=2 已发布
            TODAY + timedelta(days=30), user_ids[0] if user_ids else 1,
        )
        inserted += 1
    print(f"  ✓ 通知公告: 补充 {inserted} 条")
    return inserted


# ─────────────────────────────────────────────────────────────────────────────
# 7. 督导检查 — 填充已整改的 rectification_result，新增2条
# ─────────────────────────────────────────────────────────────────────────────
async def patch_supervision(refs):
    user_ids = refs['user_ids']
    phys_ids = refs['phys_ids']
    dept_ids = refs['dept_ids']
    plan_ids = refs['plan_ids']
    existing = refs['super_rows']

    # 更新已整改记录的 rectification_result
    updated = 0
    for r in existing:
        if r['status'] == 3:
            await db.execute(
                "UPDATE supervision_record "
                "SET rectification_result = $1, rectified_at = NOW(), updated_at = NOW() "
                "WHERE id = $2 AND (rectification_result IS NULL OR rectification_result = '')",
                random.choice(SUGGESTION_REMEDIES), r['id'],
            )
            updated += 1

    # 新增2条
    inserted = 0
    for i in range(2):
        await db.execute(
            "INSERT INTO supervision_record "
            "(plan_id, physician_id, dept_id, check_type, check_date, status, result, issue_desc, "
            " rectification_deadline, inspector_id, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11) ON CONFLICT DO NOTHING",
            random.choice(plan_ids), random.choice(phys_ids), random.choice(dept_ids),
            random.choice(['handover', 'rounds_tier3', 'difficult_case', 'prescription_review']),
            TODAY - timedelta(days=random.randint(0, 30)),
            random.choice([0, 1, 2, 3]), random.choice([1, 2, 3]),
            random.choice(SUGGESTION_ISSUES),
            TODAY + timedelta(days=random.randint(1, 14)),
            user_ids[1] if len(user_ids) > 1 else user_ids[0],
            user_ids[1] if len(user_ids) > 1 else user_ids[0],
        )
        inserted += 1
    print(f"  ✓ 督导检查: 更新 {updated} 条，补充 {inserted} 条")
    return updated + inserted


# ─────────────────────────────────────────────────────────────────────────────
# 8. 不良事件 — 填充调查字段，新增2条
# ─────────────────────────────────────────────────────────────────────────────
async def patch_incident(refs):
    user_ids = refs['user_ids']
    phys_ids = refs['phys_ids']
    dept_ids = refs['dept_ids']

    existing = refs['incident_rows']

    # 更新已调查中或已整改的记录，填充调查字段
    updated = 0
    for r in existing:
        if r['status'] in (1, 2, 3):
            await db.execute(
                "UPDATE incident_report "
                "SET investigation_result = $1, root_cause = $2, rectification_plan = $3, "
                "    updated_at = NOW() "
                "WHERE id = $4 AND (investigation_result IS NULL OR investigation_result = '')",
                '已查明原因，患者恢复良好', random.choice(ROOT_CAUSES),
                random.choice(RECTIFICATION_PLANS), r['id'],
            )
            updated += 1

    # 新增2条
    inserted = 0
    for i in range(2):
        report_no = f"INC-{TODAY.strftime('%Y%m%d')}-{3000 + inserted}"
        await db.execute(
            "INSERT INTO incident_report "
            "(report_no, reporter_id, physician_id, dept_id, incident_type, incident_level, "
            " occur_time, description, patient_influence, immediate_measure, status, "
            " investigator_id, is_anonymous, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14) ON CONFLICT DO NOTHING",
            report_no, random.choice(user_ids) if user_ids else 1,
            random.choice(phys_ids) if phys_ids else 1, random.choice(dept_ids),
            random.choice(['medication', 'surgery', 'fall', 'pressure_ulcer', 'transfusion', 'device']),
            random.choice([1, 2, 3]), NOW - timedelta(days=random.randint(0, 60)),
            random.choice(INCIDENT_DESC), random.choice(['轻微影响', '中度影响', '严重影响']),
            random.choice(['已处理', '观察中', '进一步处理']), random.choice([0, 1, 2, 3]),
            random.choice(user_ids) if user_ids else 1, random.choice([0, 1]),
            random.choice(user_ids) if user_ids else 1,
        )
        inserted += 1
    print(f"  ✓ 不良事件: 更新 {updated} 条，补充 {inserted} 条")
    return updated + inserted


# ─────────────────────────────────────────────────────────────────────────────
# 统计各模块数据量
# ─────────────────────────────────────────────────────────────────────────────
async def print_stats():
    tables = [
        ('surgery_report', '重大手术'),
        ('policy_doc', '制度文档'),
        ('schedule', '排班管理'),
        ('virtue_log', '医德医风'),
        ('consultation', '会诊管理'),
        ('notice', '通知公告'),
        ('supervision_record', '督导检查'),
        ('incident_report', '不良事件'),
    ]
    print("\n" + "=" * 60)
    print("各模块数据量统计")
    print("=" * 60)
    all_ok = True
    for table, label in tables:
        count = await db.fetchval(f"SELECT COUNT(*) FROM {table} WHERE is_deleted = 0")
        status = "✓" if count >= 10 else "✗ 不足10条"
        if count < 10:
            all_ok = False
        print(f"  {label:12s} ({table}): {count} 条  {status}")
    print("=" * 60)
    return all_ok


# ─────────────────────────────────────────────────────────────────────────────
# 主函数
# ─────────────────────────────────────────────────────────────────────────────
async def main():
    print("=" * 60)
    print("patch_seed.py — 补充演示数据")
    print("=" * 60)

    await db.connect()
    refs = await get_refs()
    print(f"  医师: {len(refs['phys_ids'])} | 科室: {len(refs['dept_ids'])} | "
          f"用户: {len(refs['user_ids'])} | 计划: {len(refs['plan_ids'])}\n")

    total = 0
    total += await patch_surgery(refs)
    total += await patch_policies(refs)
    total += await patch_schedule(refs)
    total += await patch_virtue(refs)
    total += await patch_consultation(refs)
    total += await patch_notice(refs)
    total += await patch_supervision(refs)
    total += await patch_incident(refs)

    ok = await print_stats()
    print(f"\n本次共补充/更新 {total} 条记录")
    print("✓ 完成" if ok else "✗ 部分模块不足10条，请检查")


if __name__ == '__main__':
    asyncio.run(main())
