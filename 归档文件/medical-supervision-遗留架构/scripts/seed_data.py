# 模拟数据生成脚本

"""
生成系统演示数据，确保每一张界面都能展示真实数据。
运行方式：python3 seed_data.py
"""
import sys
import asyncio
from datetime import datetime, timedelta, date
import random

sys.path.insert(0, '/Users/aden/PycharmProjects/aden-zw/Claudezw/YWJG/medical-supervision/services/backend')

from src.database import db
from src.core.security import hash_password

DOCTOR_NAMES = [
    '张伟', '王芳', '李娜', '刘洋', '陈静', '杨敏', '赵磊', '黄丽',
    '周杰', '吴婷', '郑浩', '孙燕', '马超', '朱丽', '胡军', '林雪',
    '何强', '高梅', '罗明', '梁红',
]

ID_CARDS = [
    '110101198506150011', '110101199003200022', '110101199208100033',
    '110101198811250044', '110101199502140055', '110101198604180066',
    '110101199107030077', '110101198912150088', '110101199305220099',
    '110101198709080100', '110101199411300111', '110101198402140122',
    '110101199606250133', '110101198308070144', '110101199704120155',
    '110101198512300166', '110101199209180177', '110101198803250188',
    '110101199110090199', '110101198607140200',
]

TITLE_OPTIONS = ['051', '061', '071']
TITLE_NAMES = {'051': '住院医师', '061': '主治医师', '071': '副主任医师'}
PHONE_PREFIXES = ['13800138001', '13900139002', '13700137003', '13600136004', '13500136005']
DEPT_CODES = ['DEPT001001', 'DEPT001002', 'DEPT001003', 'DEPT002001', 'DEPT002002']
SCHOOLS = ['北京协和医学院', '北京大学医学部', '北京中医药大学', '复旦大学上海医学院', '上海交通大学医学院']
MAJORS = ['消化内科', '呼吸内科', '心血管内科', '普通外科', '骨科']
DEGREES = ['博士', '硕士', '本科']
EDU_LEVELS = ['研究生', '本科', '博士']
TITLE_LOG_TYPES = ['晋升', '聘任', '考核', '注册']
INCIDENT_TYPES = ['medication', 'surgery', 'fall', 'pressure_ulcer', 'transfusion', 'device']
INCIDENT_LEVELS = [1, 2, 3, 4]
INCIDENT_STATUS = [0, 1, 2, 3]
INCIDENT_DESC = [
    '患者用药后出现过敏反应', '手术部位错误标记', '住院患者跌倒',
    '压疮分期评估不准确', '输血反应', '医疗设备故障',
    '标本送检延误', '出院带药交代不清',
]


async def delete_all():
    """按外键依赖倒序清理所有表（被引用的先删）."""
    delete_order = [
        'notice_read',
        'incident_investigation',
        'physician_title_log',
        'physician_education',
        'residency_total',
        'quality_data',
        'schedule',
        'sys_role_permission',
        'sys_permission',
        'credential',
        'consultation',
        'surgery_report',
        'supervision_record',
        'incident_report',
        'physician',
        'policy_doc',
        'notice',
        'virtue_log',
        'supervision_plan',
        'sys_user',
        'sys_role',
        'department',
        'credential_type',
        'dict_item',
        'sys_config',
        'quality_indicator',
    ]
    for t in delete_order:
        try:
            await db.execute("SELECT set_config('app.user_id', '1', true)")
            await db.execute("SELECT set_config('app.user_name', 'system', true)")
            await db.execute("SELECT set_config('app.module', 'seed', true)")
            await db.execute(f"DELETE FROM {t}")
            print(f"  ✓ 清理 {t}")
        except Exception as e:
            print(f"  ✗ 清理 {t} 失败: {e}")


async def seed_all():
    """生成全部模拟数据."""
    await db.connect()
    await delete_all()

    print("\n正在生成角色数据...")
    role_ids = await seed_roles()
    print(f"  → {len(role_ids)} 个角色")

    print("正在生成科室数据...")
    dept_ids = await seed_departments()
    print(f"  → {len(dept_ids)} 个科室")

    print("正在生成用户数据...")
    user_ids = await seed_users(role_ids, dept_ids)
    print(f"  → {len(user_ids)} 个用户")

    print("正在生成医师数据...")
    physician_ids = await seed_physicians(role_ids, dept_ids, user_ids)
    print(f"  → {len(physician_ids)} 位医师")

    print("正在生成资质授权...")
    await seed_credentials(physician_ids, user_ids)
    count = await db.fetchval("SELECT COUNT(*) FROM credential WHERE is_deleted = 0")
    print(f"  → {count} 条资质")

    print("正在生成督导计划...")
    await seed_supervision_plan(user_ids)
    print("正在生成督导检查...")
    await seed_supervisions(physician_ids, dept_ids, user_ids)
    count = await db.fetchval("SELECT COUNT(*) FROM supervision_record WHERE is_deleted = 0")
    print(f"  → {count} 条记录")

    print("正在生成不良事件...")
    await seed_incidents(physician_ids, dept_ids, user_ids)
    count = await db.fetchval("SELECT COUNT(*) FROM incident_report WHERE is_deleted = 0")
    print(f"  → {count} 条事件")

    print("正在生成会诊...")
    await seed_consultations(physician_ids, dept_ids, user_ids)
    count = await db.fetchval("SELECT COUNT(*) FROM consultation WHERE is_deleted = 0")
    print(f"  → {count} 条会诊")

    print("正在生成重大手术...")
    await seed_surgery_reports(physician_ids, dept_ids, user_ids)
    count = await db.fetchval("SELECT COUNT(*) FROM surgery_report WHERE is_deleted = 0")
    print(f"  → {count} 条手术")

    print("正在生成通知...")
    await seed_notices(user_ids)
    count = await db.fetchval("SELECT COUNT(*) FROM notice WHERE is_deleted = 0")
    print(f"  → {count} 条通知")

    print("正在生成制度文档...")
    await seed_policies(user_ids)
    count = await db.fetchval("SELECT COUNT(*) FROM policy_doc WHERE is_deleted = 0 AND is_active = 1")
    print(f"  → {count} 条制度")

    print("正在生成医德医风...")
    await seed_virtues(physician_ids, dept_ids, user_ids)
    count = await db.fetchval("SELECT COUNT(*) FROM virtue_log WHERE is_deleted = 0")
    print(f"  → {count} 条记录")

    print("正在生成辅助表数据...")
    await seed_physician_education(physician_ids)
    await seed_physician_title_log(physician_ids, user_ids)
    await seed_schedule(physician_ids, dept_ids, user_ids)
    await seed_quality_indicators()
    await seed_quality_data(dept_ids)
    await seed_sys_permissions()
    await seed_sys_role_permissions(role_ids)
    await seed_sys_config(user_ids)
    await seed_dict_items()
    await seed_incident_investigations(physician_ids, dept_ids, user_ids)
    await seed_residency_total(physician_ids, dept_ids, user_ids)


# ─────────────────────────────────────────────────────────────────────────────
# 角色
# ─────────────────────────────────────────────────────────────────────────────
async def seed_roles() -> dict:
    roles = [
        ('admin', '系统管理员', 100),
        ('med_admin', '医务科管理员', 80),
        ('dept_head', '科室主任', 60),
        ('physician', '普通医师', 40),
        ('qc_staff', '质控人员', 50),
        ('leader', '院领导', 70),
    ]
    role_ids = {}
    for code, name, level in roles:
        await db.execute(
            "INSERT INTO sys_role (role_code, role_name, level) "
            "VALUES ($1, $2, $3) ON CONFLICT (role_code) DO NOTHING",
            code, name, level,
        )
        row = await db.fetchrow("SELECT id FROM sys_role WHERE role_code = $1", code)
        role_ids[code] = row['id']
    return role_ids


# ─────────────────────────────────────────────────────────────────────────────
# 科室
# ─────────────────────────────────────────────────────────────────────────────
async def seed_departments() -> dict:
    departments = [
        ('DEPT001', None, '内科', '临床', 1, '李主任', '13800138001'),
        ('DEPT001001', 'DEPT001', '消化内科', '临床', 2, '王主任', '13800138002'),
        ('DEPT001002', 'DEPT001', '呼吸内科', '临床', 3, '张主任', '13800138003'),
        ('DEPT001003', 'DEPT001', '心血管内科', '临床', 4, '陈主任', '13800138004'),
        ('DEPT002', None, '外科', '临床', 5, '赵主任', '13800138005'),
        ('DEPT002001', 'DEPT002', '普通外科', '临床', 6, '刘主任', '13800138006'),
        ('DEPT002002', 'DEPT002', '骨科', '临床', 7, '孙主任', '13800138007'),
        ('DEPT003', None, '妇产科', '临床', 8, '周主任', '13800138008'),
        ('DEPT004', None, '儿科', '临床', 9, '吴主任', '13800138009'),
        ('DEPT005', None, '医务科', '行政', 10, '郑主任', '13800138010'),
        ('DEPT006', None, '质控科', '行政', 11, '何主任', '13800138011'),
        ('DEPT007', None, '药剂科', '医技', 12, '高主任', '13800138012'),
    ]
    dept_ids = {}
    # 先插入无父级的科室
    for dept in departments:
        if dept[1] is not None:
            continue
        await db.execute(
            "INSERT INTO department (dept_code, parent_id, dept_name, category, sort_order, contact_person, contact_phone) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7) ON CONFLICT (dept_code) DO NOTHING",
            dept[0], None, dept[2], dept[3], dept[4], dept[5], dept[6],
        )
        row = await db.fetchrow("SELECT id FROM department WHERE dept_code = $1", dept[0])
        dept_ids[dept[0]] = row['id']
    # 再插入有父级的科室（用实际ID）
    for dept in departments:
        if dept[1] is None:
            continue
        parent_id = dept_ids.get(dept[1])
        await db.execute(
            "INSERT INTO department (dept_code, parent_id, dept_name, category, sort_order, contact_person, contact_phone) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7) ON CONFLICT (dept_code) DO NOTHING",
            dept[0], parent_id, dept[2], dept[3], dept[4], dept[5], dept[6],
        )
        row = await db.fetchrow("SELECT id FROM department WHERE dept_code = $1", dept[0])
        dept_ids[dept[0]] = row['id']
    return dept_ids


# ─────────────────────────────────────────────────────────────────────────────
# 用户
# ─────────────────────────────────────────────────────────────────────────────
async def seed_users(role_ids: dict, dept_ids: dict) -> list:
    users = []
    admin_users = [
        ('user_admin', 'admin', '系统管理员', None),
        ('user_med_admin', 'med_admin', '医务科管理员', None),
        ('user_dept_head', 'dept_head', '内科主任', dept_ids.get('DEPT001')),
        ('user_physician', 'physician', '张伟', dept_ids.get('DEPT001001')),
        ('user_qc_staff', 'qc_staff', '质控检查员', None),
        ('user_leader', 'leader', '院领导', None),
    ]
    for username, role_code, real_name, dept_id in admin_users:
        await db.execute(
            "INSERT INTO sys_user (username, password_hash, real_name, role_id, dept_id, status) "
            "VALUES ($1, $2, $3, $4, $5, 1) ON CONFLICT (username) DO NOTHING",
            username, hash_password("Test@123"), real_name, role_ids[role_code], dept_id,
        )
        row = await db.fetchrow("SELECT id FROM sys_user WHERE username = $1", username)
        if row:
            users.append(row['id'])

    dept_roles = {
        'DEPT001001': '消化内科主任', 'DEPT001002': '呼吸内科主任',
        'DEPT001003': '心血管内科主任', 'DEPT002001': '普外科主任',
        'DEPT002002': '骨科主任',
    }
    for dept_code, name in dept_roles.items():
        dept_id = dept_ids.get(dept_code)
        if not dept_id:
            continue
        await db.execute(
            "INSERT INTO sys_user (username, password_hash, real_name, role_id, dept_id, status) "
            "VALUES ($1, $2, $3, $4, $5, 1) ON CONFLICT (username) DO NOTHING",
            f"user_dept_{dept_code}", hash_password("Test@123"), name,
            role_ids['dept_head'], dept_id,
        )

    for i in range(1, 21):
        code = f"PHY-2026-{i:04d}"
        row = await db.fetchrow("SELECT id, dept_id FROM physician WHERE physician_code = $1", code)
        if row:
            phys_id = row['id']
            dept_id = row['dept_id']
            await db.execute(
                "INSERT INTO sys_user (username, password_hash, real_name, role_id, physician_id, dept_id, status) "
                "VALUES ($1, $2, $3, $4, $5, $6, 1) ON CONFLICT (username) DO NOTHING",
                f"user_phys_{i:04d}", hash_password("Test@123"), DOCTOR_NAMES[i - 1],
                role_ids['physician'], phys_id, dept_id,
            )
            users.append((await db.fetchrow("SELECT id FROM sys_user WHERE username = $1", f"user_phys_{i:04d}"))['id'])

    return users


# ─────────────────────────────────────────────────────────────────────────────
# 医师
# ─────────────────────────────────────────────────────────────────────────────
async def seed_physicians(role_ids: dict, dept_ids: dict, user_ids: list) -> dict:
    physician_ids = {}
    for i, name in enumerate(DOCTOR_NAMES, 1):
        code = f"PHY-2026-{i:04d}"
        practitioner_no = f"11000020260{i:04d}"
        title_code = TITLE_OPTIONS[i % 3]
        dept_code = DEPT_CODES[i % len(DEPT_CODES)]
        dept_id = dept_ids[dept_code]
        birth_date = date(1980 + (i % 20), (i % 12) + 1, (i % 28) + 1)
        id_card = ID_CARDS[i - 1] if i <= len(ID_CARDS) else f"110101{(1980 + (i % 20)):04d}{((i % 12) + 1):02d}{((i % 28) + 1):02d}{(i * 777) % 9000 + 1000:04d}"
        created_by = user_ids[0] if user_ids else 1

        await db.execute(
            "INSERT INTO physician (physician_code, practitioner_no, name, gender, birth_date, "
            "id_card_encrypted, phone_encrypted, dept_id, title_code, title_name, practice_category, "
            "practice_scope, practice_location, status, hire_date, created_by, is_deleted) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, 0) "
            "ON CONFLICT (physician_code) DO NOTHING",
            code, practitioner_no, name, i % 2, birth_date,
            id_card, PHONE_PREFIXES[i % len(PHONE_PREFIXES)], dept_id,
            title_code, TITLE_NAMES.get(title_code, '主治医师'), '临床',
            DEPT_CODES[i % len(DEPT_CODES)], '本院', 1,
            date(2015 + (i % 8), (i % 12) + 1, (i % 28) + 1),
            created_by,
        )
        row = await db.fetchrow("SELECT id FROM physician WHERE physician_code = $1", code)
        if row:
            physician_ids[code] = row['id']
    return physician_ids


# ─────────────────────────────────────────────────────────────────────────────
# 资质授权
# ─────────────────────────────────────────────────────────────────────────────
async def seed_credentials(physician_ids: dict, user_ids: list):
    now = datetime.now()
    cred_types = [
        ('prescription_antibiotic', '抗菌药物', '限制使用级抗菌药物处方权'),
        ('surgery_level_2', '手术', '二级手术权限'),
        ('surgery_level_3', '手术', '三级手术权限'),
        ('prescription_narcotic', '麻醉药品', '麻醉药品处方权'),
    ]
    codes = list(physician_ids.keys())
    for i, (cred_type, subtype, scope) in enumerate(cred_types):
        if i >= len(codes):
            break
        apply_no = f"CRED-{now.strftime('%Y%m%d')}-{codes[i][-4:]}"
        await db.execute(
            "INSERT INTO credential (apply_no, physician_id, credential_type, credential_subtype, "
            "scope, status, apply_date, effective_date, expiry_date, approved_by, approve_comment) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11) ON CONFLICT DO NOTHING",
            apply_no, physician_ids[codes[i]], cred_type, subtype, scope,
            1, now - timedelta(days=random.randint(180, 730)),
            now - timedelta(days=random.randint(0, 30)),
            now + timedelta(days=random.randint(30, 365)),
            user_ids[1] if len(user_ids) > 1 else user_ids[0], '批准',
        )


# ─────────────────────────────────────────────────────────────────────────────
# 督导检查
# ─────────────────────────────────────────────────────────────────────────────
async def seed_supervisions(physician_ids: dict, dept_ids: dict, user_ids: list):
    now = datetime.now()
    check_types = ['handover', 'rounds_tier3', 'difficult_case', 'prescription_review']
    results = [1, 2, 3]
    issues = [
        '交接班记录不完整', '三级查房记录不规范', '疑难病例讨论记录缺失',
        '抗菌药物使用不合理', '病历书写不及时', '知情同意书签署不完整',
        '手术安全核查漏项', '处方点评不合格',
    ]
    plans = await db.fetch("SELECT id FROM supervision_plan WHERE is_deleted = 0")
    plan_ids = [p['id'] for p in plans] if plans else [1]
    for i in range(20):
        await db.execute(
            "INSERT INTO supervision_record (plan_id, physician_id, dept_id, check_type, check_date, "
            "status, result, issue_desc, rectification_deadline, inspector_id, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11) ON CONFLICT DO NOTHING",
            random.choice(plan_ids), random.choice(list(physician_ids.values())),
            random.choice(list(dept_ids.values())), random.choice(check_types),
            now - timedelta(days=random.randint(0, 60)),
            random.randint(0, 3), random.choice(results),
            random.choice(issues),
            now + timedelta(days=random.randint(1, 14)),
            user_ids[1] if len(user_ids) > 1 else user_ids[0],
            user_ids[1] if len(user_ids) > 1 else user_ids[0],
        )


# ─────────────────────────────────────────────────────────────────────────────
# 不良事件
# ─────────────────────────────────────────────────────────────────────────────
async def seed_incidents(physician_ids: dict, dept_ids: dict, user_ids: list):
    now = datetime.now()
    for i in range(25):
        report_no = f"INC-{now.strftime('%Y%m%d')}-{i:04d}"
        await db.execute(
            "INSERT INTO incident_report (report_no, reporter_id, physician_id, dept_id, "
            "incident_type, incident_level, occur_time, description, patient_influence, "
            "immediate_measure, status, investigator_id, is_anonymous, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14) ON CONFLICT DO NOTHING",
            report_no, random.choice(user_ids) if user_ids else 1,
            random.choice(list(physician_ids.values())) if physician_ids else 1,
            random.choice(list(dept_ids.values())), random.choice(INCIDENT_TYPES),
            random.choice(INCIDENT_LEVELS), now - timedelta(days=random.randint(0, 120)),
            random.choice(INCIDENT_DESC), random.choice(['轻微影响', '中度影响', '严重影响']),
            random.choice(['已处理', '观察中', '进一步处理']),
            random.choice(INCIDENT_STATUS), random.choice(user_ids) if user_ids else 1,
            random.choice([0, 1]), random.choice(user_ids) if user_ids else 1,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 会诊
# ─────────────────────────────────────────────────────────────────────────────
async def seed_consultations(physician_ids: dict, dept_ids: dict, user_ids: list):
    now = datetime.now()
    for i in range(12):
        consult_no = f"CON-{now.strftime('%Y%m%d')}-{i:04d}"
        await db.execute(
            "INSERT INTO consultation (consult_no, type, apply_dept_id, applicant_id, "
            "target_dept_id, target_physician_id, consult_reason, consult_type, "
            "required_time, status, sms_notified, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12) ON CONFLICT DO NOTHING",
            consult_no, random.choice(['internal', 'external', 'multidisciplinary']),
            random.choice(list(dept_ids.values())), random.choice(user_ids) if user_ids else 1,
            random.choice(list(dept_ids.values())), random.choice(list(physician_ids.values())) if physician_ids else 1,
            f'会诊请求{i + 1}: 患者病情复杂，需要多科室协作诊疗',
            random.choice(['普通会诊', '紧急会诊', '多学科会诊']),
            now + timedelta(hours=random.randint(1, 48)), random.randint(0, 3),
            random.choice([0, 1]), random.choice(user_ids) if user_ids else 1,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 重大手术
# ─────────────────────────────────────────────────────────────────────────────
async def seed_surgery_reports(physician_ids: dict, dept_ids: dict, user_ids: list):
    now = datetime.now()
    surgeries = [
        '腹腔镜胆囊切除术', '冠状动脉支架植入术', '膝关节置换术',
        '甲状腺全切除术', '开颅血肿清除术', '心脏瓣膜置换术',
        '肝癌切除术', '食管癌根治术',
    ]
    for i, name in enumerate(surgeries):
        report_no = f"SR-{now.strftime('%Y%m%d')}-{i:04d}"
        await db.execute(
            "INSERT INTO surgery_report (report_no, physician_id, dept_id, surgery_name, surgery_level, "
            "surgery_date, report_reason, status, approved_by, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) ON CONFLICT DO NOTHING",
            report_no, random.choice(list(physician_ids.values())) if physician_ids else 1,
            random.choice(list(dept_ids.values())), name,
            random.randint(1, 4), now + timedelta(days=random.randint(1, 14)),
            random.choice(['择期手术', '紧急手术']), random.randint(0, 3),
            user_ids[1] if len(user_ids) > 1 else user_ids[0], user_ids[0] if user_ids else 1,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 通知
# ─────────────────────────────────────────────────────────────────────────────
async def seed_notices(user_ids: list):
    now = datetime.now()
    titles = [
        '关于加强抗菌药物管理的通知', '关于2026年度医师考核工作的通知',
        '医务科季度工作会议通知', '关于开展医疗质量提升专项行动的通知',
        '关于规范处方行为的通知', '2026年医师定期考核安排',
        '关于进一步加强医疗核心制度落实的通知', '医务科2026年工作要点',
        '关于调整医师值班安排的通知', '关于规范病历书写要求的通知',
    ]
    for i, title in enumerate(titles):
        await db.execute(
            "INSERT INTO notice (title, content, notice_type, target_scope, publisher_id, published_at, status, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8) ON CONFLICT DO NOTHING",
            title, f'这是第{i + 1}条通知的详细内容，涉及医疗质量管理相关工作要求...',
            random.choice(['general', 'urgent', 'meeting']), 'all',
            user_ids[1] if len(user_ids) > 1 else user_ids[0],
            now - timedelta(days=random.randint(0, 30)), 1,
            user_ids[0] if user_ids else 1,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 制度文档
# ─────────────────────────────────────────────────────────────────────────────
async def seed_policies(user_ids: list):
    now = datetime.now()
    policies = [
        ('POL001', '院级制度', '医疗核心制度汇编', 'v3.0', '根据最新医疗管理规范，对十八项核心制度进行修订完善...'),
        ('POL002', '医务科', '医师资质授权管理办法', 'v2.1', '为规范医师资质授权管理，保障医疗质量和患者安全...'),
        ('POL003', '外科', '手术分级管理制度', 'v1.5', '为规范手术分级管理，确保手术安全...'),
        ('POL004', '药剂科', '抗菌药物分级管理制度', 'v3.0', '为加强抗菌药物临床应用管理...'),
        ('POL005', '质控科', '医疗不良事件报告制度', 'v1.2', '为建立医疗安全（不良）事件报告系统...'),
        ('POL006', '医务科', '会诊管理制度', 'v2.0', '为规范会诊管理，提高会诊质量...'),
        ('POL007', '院级制度', '病历书写基本规范', 'v4.0', '为规范病历书写，提高病历质量...'),
    ]
    for p in policies:
        await db.execute(
            "INSERT INTO policy_doc (doc_code, category, title, version, content, publish_date, is_active, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8) ON CONFLICT DO NOTHING",
            *p, now.date(), 1, user_ids[0] if user_ids else 1,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 医德医风
# ─────────────────────────────────────────────────────────────────────────────
async def seed_virtues(physician_ids: dict, dept_ids: dict, user_ids: list):
    now = datetime.now()
    event_types = ['banner', 'thank_letter', 'refuse_red_envelope', 'commendation']
    descriptions = [
        '收到患者锦旗表扬，医术精湛、服务周到',
        '收到患者感谢信，对医师服务态度高度认可',
        '拒收患者红包，坚守医德底线',
        '获医院年度医德医风先进个人表彰',
        '连续三年收到患者锦旗表扬',
        '主动放弃休假，全力抢救危重患者',
        '为贫困患者垫付医疗费用',
        '荣获患者最满意医师称号',
    ]
    phys_ids = list(physician_ids.values())
    all_user_ids = await db.fetch("SELECT id FROM sys_user WHERE is_deleted = 0")
    user_id_list = [u['id'] for u in all_user_ids] if all_user_ids else [1]
    for i in range(15):
        if not phys_ids:
            break
        await db.execute(
            "INSERT INTO virtue_log (physician_id, dept_id, event_type, event_date, description, reported_by, created_at) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7) ON CONFLICT DO NOTHING",
            random.choice(phys_ids), random.choice(list(dept_ids.values())),
            random.choice(event_types), now - timedelta(days=random.randint(0, 365)),
            random.choice(descriptions), random.choice(user_id_list), now,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 医师教育背景
# ─────────────────────────────────────────────────────────────────────────────
async def seed_physician_education(physician_ids: dict):
    phys_ids = list(physician_ids.values())
    if not phys_ids:
        return
    for i in range(min(15, len(phys_ids))):
        await db.execute(
            "INSERT INTO physician_education (physician_id, education_level, school, major, degree, start_date, graduate_date, is_primary) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8) ON CONFLICT DO NOTHING",
            phys_ids[i % len(phys_ids)], random.choice(EDU_LEVELS),
            random.choice(SCHOOLS), random.choice(MAJORS), random.choice(DEGREES),
            date(2000 + (i % 10), 9, 1), date(2004 + (i % 10), 6, 30),
            1 if i % 3 == 0 else 0,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 医师职称记录
# ─────────────────────────────────────────────────────────────────────────────
async def seed_physician_title_log(physician_ids: dict, user_ids: list):
    phys_ids = list(physician_ids.values())
    if not phys_ids:
        return
    for i in range(min(10, len(phys_ids))):
        await db.execute(
            "INSERT INTO physician_title_log (physician_id, old_title_code, old_title_name, new_title_code, new_title_name, change_reason, approved_by, status) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8) ON CONFLICT DO NOTHING",
            phys_ids[i % len(phys_ids)],
            TITLE_NAMES.get(random.choice(TITLE_OPTIONS)), TITLE_NAMES.get(random.choice(TITLE_OPTIONS)),
            TITLE_NAMES.get(TITLE_OPTIONS[i % 3]), TITLE_NAMES.get(TITLE_OPTIONS[i % 3]),
            random.choice(TITLE_LOG_TYPES),
            user_ids[1] if len(user_ids) > 1 else user_ids[0],
            random.choice([1, 2]),
        )


# ─────────────────────────────────────────────────────────────────────────────
# 排班
# ─────────────────────────────────────────────────────────────────────────────
async def seed_schedule(physician_ids: dict, dept_ids: dict, user_ids: list):
    now = datetime.now()
    phys_ids = list(physician_ids.values())
    dept_list = list(dept_ids.values())
    if not phys_ids:
        return
    for i in range(10):
        await db.execute(
            "INSERT INTO schedule (physician_id, dept_id, schedule_date, shift_type, status) "
            "VALUES ($1, $2, $3, $4, $5) ON CONFLICT DO NOTHING",
            phys_ids[i % len(phys_ids)], random.choice(dept_list),
            now.date() + timedelta(days=i), random.choice(['morning', 'afternoon', 'night']),
            1,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 督导计划
# ─────────────────────────────────────────────────────────────────────────────
async def seed_supervision_plan(user_ids: list):
    now = datetime.now()
    plan_names = [
        '2026年度第一季度督导检查计划', '2026年度第二季度督导检查计划',
        '抗菌药物专项督查计划', '病历质量专项督查计划',
    ]
    for i, name in enumerate(plan_names):
        await db.execute(
            "INSERT INTO supervision_plan (plan_name, check_type, frequency, start_date, end_date, status, created_by) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7) ON CONFLICT DO NOTHING",
            name, random.choice(['handover', 'rounds_tier3', 'difficult_case', 'prescription_review']),
            'monthly',
            now.date() + timedelta(days=i * 30), now.date() + timedelta(days=i * 30 + 90),
            1, user_ids[0] if user_ids else 1,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 质控指标
# ─────────────────────────────────────────────────────────────────────────────
async def seed_quality_indicators():
    indicators = [
        ('QI001', 'avg_length_of_stay', 'clinical', 'COUNT(days)/COUNT(patients)', 'HIS', 8.0, 6.0, 10.0, '天', 'monthly'),
        ('QI002', 'surgery_rate', 'clinical', 'COUNT(surgeries)/COUNT(admissions)', 'HIS', 0.3, 0.2, 0.5, '比率', 'monthly'),
        ('QI003', 'antibiotic_usage_rate', 'clinical', 'COUNT(prescriptions)/COUNT(total)', 'HIS', 0.4, 0.3, 0.5, '比率', 'monthly'),
        ('QI004', 'medical_record_quality_rate', 'quality', 'COUNT(pass)/COUNT(total)', 'EMR', 0.95, 0.90, 1.0, '比率', 'monthly'),
        ('QI005', 'incident_report_rate', 'quality', 'COUNT(reports)/COUNT(events)', 'MDM', 1.0, 0.8, 1.0, '比率', 'monthly'),
    ]
    for ind in indicators:
        await db.execute(
            "INSERT INTO quality_indicator (indicator_code, indicator_name, category, formula, data_source, target_value, threshold_low, threshold_high, unit, refresh_cycle, is_active) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 1) ON CONFLICT DO NOTHING",
            ind[0], ind[1], ind[2], ind[3], ind[4], ind[5], ind[6], ind[7], ind[8], ind[9],
        )


# ─────────────────────────────────────────────────────────────────────────────
# 质控数据
# ─────────────────────────────────────────────────────────────────────────────
async def seed_quality_data(dept_ids: dict):
    now = datetime.now()
    dept_list = list(dept_ids.values())
    if not dept_list:
        return
    for i in range(15):
        await db.execute(
            "INSERT INTO quality_data (indicator_code, dept_id, period_start, period_end, value, unit) "
            "VALUES ($1, $2, $3, $4, $5, $6) ON CONFLICT DO NOTHING",
            random.choice(['QI001', 'QI002', 'QI003', 'QI004', 'QI005']),
            random.choice(dept_list), now.date() - timedelta(days=i * 7),
            now.date(), round(random.uniform(0.5, 1.0), 3), '比率',
        )


# ─────────────────────────────────────────────────────────────────────────────
# 系统配置
# ─────────────────────────────────────────────────────────────────────────────
async def seed_sys_config(user_ids: list):
    configs = [
        ('max_simultaneous_online', '100', '系统', '同时在线人数上限'),
        ('password_min_length', '8', '安全', '密码最小长度'),
        ('session_timeout_minutes', '30', '安全', '会话超时时间（分钟）'),
        ('audit_log_retention_days', '180', '安全', '审计日志保留天数'),
        ('auto_logout_minutes', '30', '安全', '自动登出时间（分钟）'),
        ('max_login_fail_count', '5', '安全', '最大登录失败次数'),
        ('login_lock_minutes', '30', '安全', '登录锁定时间（分钟）'),
        ('default_theme', 'light', '界面', '默认主题'),
        ('demo_mode_enabled', 'true', '系统', '演示模式开关'),
    ]
    for key, value, category, desc in configs:
        all_users = await db.fetch("SELECT id FROM sys_user WHERE is_deleted = 0");
        uid = all_users[0]['id'] if all_users else 1;
        await db.execute(
            "INSERT INTO sys_config (config_key, config_value, category, description, updated_by, is_deleted) "
            "VALUES ($1, $2, $3, $4, $5, 0) ON CONFLICT (config_key) DO NOTHING",
            key, value, category, desc, uid,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 字典项
# ─────────────────────────────────────────────────────────────────────────────
async def seed_dict_items():
    items = [
        ('role', 'admin', '系统管理员', None, 1),
        ('role', 'med_admin', '医务科管理员', None, 2),
        ('role', 'dept_head', '科室主任', None, 3),
        ('role', 'physician', '普通医师', None, 4),
        ('role', 'qc_staff', '质控人员', None, 5),
        ('role', 'leader', '院领导', None, 6),
        ('status', '0', '停用', None, 1),
        ('status', '1', '启用', None, 2),
        ('check_type', 'handover', '交接班检查', None, 1),
        ('check_type', 'rounds_tier3', '三级查房检查', None, 2),
        ('check_type', 'difficult_case', '疑难病例检查', None, 3),
        ('check_type', 'prescription_review', '处方点评检查', None, 4),
        ('incident_type', 'medication', '用药错误', None, 1),
        ('incident_type', 'surgery', '手术相关', None, 2),
        ('incident_type', 'fall', '跌倒/坠床', None, 3),
        ('incident_type', 'pressure_ulcer', '压力性损伤', None, 4),
        ('incident_type', 'transfusion', '输血反应', None, 5),
        ('incident_type', 'device', '医疗器械不良事件', None, 6),
        ('incident_level', '1', 'I级（警告事件）', None, 1),
        ('incident_level', '2', 'II级（不良后果事件）', None, 2),
        ('incident_level', '3', 'III级（未造成后果事件）', None, 3),
        ('incident_level', '4', 'IV级（隐患事件）', None, 4),
        ('virtue_type', 'banner', '收到锦旗', None, 1),
        ('virtue_type', 'thank_letter', '收到感谢信', None, 2),
        ('virtue_type', 'refuse_red_envelope', '拒收红包', None, 3),
        ('virtue_type', 'commendation', '表彰表扬', None, 4),
        ('notice_type', 'general', '普通通知', None, 1),
        ('notice_type', 'urgent', '紧急通知', None, 2),
        ('notice_type', 'meeting', '会议通知', None, 3),
        ('credential_type', 'prescription_antibiotic', '抗菌药物处方权', None, 1),
        ('credential_type', 'prescription_narcotic', '麻醉药品处方权', None, 2),
        ('credential_type', 'surgery_level_1', '一级手术权限', None, 3),
        ('credential_type', 'surgery_level_2', '二级手术权限', None, 4),
        ('credential_type', 'surgery_level_3', '三级手术权限', None, 5),
        ('credential_type', 'surgery_level_4', '四级手术权限', None, 6),
    ]
    for code, value, label, parent, sort in items:
        await db.execute(
            "INSERT INTO dict_item (dict_code, dict_value, dict_label, parent_code, sort_order, is_active, remark, is_deleted) "
            "VALUES ($1, $2, $3, $4, $5, 1, '', 0) ON CONFLICT DO NOTHING",
            code, value, label, parent, sort,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 系统权限
# ─────────────────────────────────────────────────────────────────────────────
async def seed_sys_permissions():
    top_perms = [
        ('dashboard', '数据看板', 'dashboard', 1),
        ('physician', '医师管理', 'physician', 2),
        ('credential', '资质授权', 'credential', 3),
        ('supervision', '督导检查', 'supervision', 4),
        ('incident', '不良事件', 'incident', 5),
        ('consultation', '会诊管理', 'consultation', 6),
        ('surgery', '手术管理', 'surgery', 7),
        ('notice', '通知公告', 'notice', 8),
        ('policy', '制度文档', 'policy', 9),
        ('virtue', '医德医风', 'virtue', 10),
        ('quality', '质量管理', 'quality', 11),
        ('system', '系统管理', 'system', 12),
    ]
    parent_map = {}
    for code, name, module, sort in top_perms:
        await db.execute(
            "INSERT INTO sys_permission (perm_code, perm_name, module, parent_id, sort_order) "
            "VALUES ($1, $2, $3, NULL, $4) ON CONFLICT (perm_code) DO NOTHING",
            code, name, module, sort,
        )
        row = await db.fetchrow("SELECT id FROM sys_permission WHERE perm_code = $1", code)
        if row:
            parent_map[code] = row['id']

    child_perms = [
        ('physician_list', '医师列表', 'physician', 1),
        ('physician_create', '新增医师', 'physician', 2),
        ('physician_edit', '编辑医师', 'physician', 3),
        ('physician_delete', '删除医师', 'physician', 4),
        ('credential_list', '资质列表', 'credential', 1),
        ('credential_approve', '资质审批', 'credential', 2),
        ('supervision_list', '检查列表', 'supervision', 1),
        ('supervision_create', '创建检查', 'supervision', 2),
        ('incident_list', '事件列表', 'incident', 1),
        ('incident_report', '事件上报', 'incident', 2),
        ('incident_investigate', '事件调查', 'incident', 3),
        ('consultation_list', '会诊列表', 'consultation', 1),
        ('consultation_apply', '申请会诊', 'consultation', 2),
        ('surgery_list', '手术列表', 'surgery', 1),
        ('surgery_approve', '手术审批', 'surgery', 2),
        ('notice_list', '通知列表', 'notice', 1),
        ('notice_create', '发布通知', 'notice', 2),
        ('policy_list', '制度列表', 'policy', 1),
        ('policy_create', '新增制度', 'policy', 2),
        ('system_users', '用户管理', 'system', 1),
        ('system_roles', '角色管理', 'system', 2),
        ('system_configs', '系统配置', 'system', 3),
        ('system_audit', '审计日志', 'system', 4),
    ]
    for code, name, parent_code, sort in child_perms:
        parent_id = parent_map.get(parent_code)
        if parent_id is None:
            continue
        await db.execute(
            "INSERT INTO sys_permission (perm_code, perm_name, module, parent_id, sort_order) "
            "VALUES ($1, $2, $3, $4, $5) ON CONFLICT (perm_code) DO NOTHING",
            code, name, parent_code, parent_id, sort,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 角色权限
# ─────────────────────────────────────────────────────────────────────────────
async def seed_sys_role_permissions(role_ids: dict):
    role_perm_codes = {
        'admin': [
            'dashboard', 'physician', 'credential', 'supervision', 'incident',
            'consultation', 'surgery', 'notice', 'policy', 'virtue', 'quality', 'system',
            'physician_list', 'physician_create', 'physician_edit', 'physician_delete',
            'credential_list', 'credential_approve',
            'supervision_list', 'supervision_create',
            'incident_list', 'incident_report', 'incident_investigate',
            'consultation_list', 'consultation_apply',
            'surgery_list', 'surgery_approve',
            'notice_list', 'notice_create',
            'policy_list', 'policy_create',
            'system_users', 'system_roles', 'system_configs', 'system_audit',
        ],
        'med_admin': [
            'dashboard', 'physician', 'credential', 'supervision', 'incident',
            'consultation', 'surgery', 'notice', 'policy', 'virtue', 'quality', 'system',
            'physician_list', 'physician_create', 'physician_edit', 'physician_delete',
            'credential_list', 'credential_approve',
            'supervision_list', 'supervision_create',
            'incident_list', 'incident_report', 'incident_investigate',
            'consultation_list', 'consultation_apply',
            'surgery_list', 'surgery_approve',
            'notice_list', 'notice_create',
            'policy_list', 'policy_create',
            'system_users', 'system_roles', 'system_configs', 'system_audit',
        ],
        'dept_head': [
            'dashboard', 'physician', 'credential', 'supervision', 'incident',
            'consultation', 'surgery', 'notice', 'policy', 'virtue', 'quality', 'system',
            'physician_list', 'physician_create', 'physician_edit', 'physician_delete',
            'credential_list', 'credential_approve',
            'supervision_list', 'supervision_create',
            'incident_list', 'incident_report', 'incident_investigate',
            'consultation_list', 'consultation_apply',
            'surgery_list', 'surgery_approve',
            'notice_list', 'notice_create',
            'policy_list', 'policy_create',
        ],
        'physician': [
            'dashboard', 'incident', 'consultation', 'notice', 'policy', 'virtue', 'quality', 'system',
        ],
        'qc_staff': [
            'dashboard', 'supervision', 'incident', 'quality',
        ],
        'leader': [
            'dashboard', 'physician', 'credential', 'supervision', 'incident',
            'consultation', 'surgery', 'notice', 'policy', 'virtue', 'quality', 'system',
            'system_users', 'system_roles', 'system_configs', 'system_audit',
        ],
    }
    for role_code, perm_codes in role_perm_codes.items():
        role_id = role_ids.get(role_code)
        if not role_id:
            continue
        for perm_code in perm_codes:
            perm_row = await db.fetchrow("SELECT id FROM sys_permission WHERE perm_code = $1", perm_code)
            if not perm_row:
                continue
            await db.execute(
                "INSERT INTO sys_role_permission (role_id, perm_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
                role_id, perm_row['id'],
            )


# ─────────────────────────────────────────────────────────────────────────────
# 事件调查
# ─────────────────────────────────────────────────────────────────────────────
async def seed_incident_investigations(physician_ids: dict, dept_ids: dict, user_ids: list):
    now = datetime.now()
    phys_ids = list(physician_ids.values())
    dept_list = list(dept_ids.values())
    if not phys_ids:
        return
    for i in range(5):
        report = await db.fetchrow("SELECT id FROM incident_report WHERE is_deleted = 0 LIMIT 1 OFFSET $1", i)
        if not report:
            break
        await db.execute(
            "INSERT INTO incident_investigation (report_id, investigator_id, investigation_date, investigation_result, "
            "root_cause_analysis, rectification_plan, rectification_deadline, status) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8) ON CONFLICT DO NOTHING",
            report['id'], random.choice(user_ids) if user_ids else 1,
            now - timedelta(days=random.randint(1, 30)), '已查明原因',
            '操作不规范', '加强培训，完善流程',
            now + timedelta(days=random.randint(1, 14)), 1,
        )


# ─────────────────────────────────────────────────────────────────────────────
# 规培数据
# ─────────────────────────────────────────────────────────────────────────────
async def seed_residency_total(physician_ids: dict, dept_ids: dict, user_ids: list):
    now = datetime.now()
    phys_ids = list(physician_ids.values())
    dept_list = list(dept_ids.values())
    if not phys_ids:
        return
    for i in range(5):
        await db.execute(
            "INSERT INTO residency_total (physician_id, dept_id, start_date, end_date, status, approved_by) "
            "VALUES ($1, $2, $3, $4, $5, $6) ON CONFLICT DO NOTHING",
            phys_ids[i % len(phys_ids)], random.choice(dept_list),
            date(now.year, 9, 1), date(now.year, 6, 30),
            random.choice([1, 2]), user_ids[1] if len(user_ids) > 1 else user_ids[0],
        )


if __name__ == '__main__':
    asyncio.run(seed_all())
