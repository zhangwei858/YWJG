#!/usr/bin/env python3
"""
第三方数据对接规范生成器
生成10个Excel对接文档，每个Sheet为单一主题的数据字段清单
字段基于 PostgreSQL medical_supervision 数据库实际表结构
"""

import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

OUTPUT_DIR = "/Users/aden/PycharmProjects/aden-zw/Claudezw/YWJG/docs/第三方数据对接规范"

# ─── 通用样式 ───────────────────────────────────────────────────────────────

HEADER_FONT = Font(name="微软雅黑", bold=True, size=11, color="FFFFFF")
HEADER_FILL = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
HEADER_ALIGN = Alignment(horizontal="center", vertical="center", wrap_text=True)

CELL_FONT = Font(name="微软雅黑", size=10)
CELL_ALIGN_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
CELL_ALIGN_CENTER = Alignment(horizontal="center", vertical="center")

THIN_BORDER = Border(
    left=Side(style="thin", color="BFBFBF"),
    right=Side(style="thin", color="BFBFBF"),
    top=Side(style="thin", color="BFBFBF"),
    bottom=Side(style="thin", color="BFBFBF"),
)

ALT_FILL = PatternFill(start_color="DEEAF1", end_color="DEEAF1", fill_type="solid")


# ─── 字段数据定义（基于数据库实际表结构） ────────────────────────────────────

TOPICS = [
    # (sheet名, 列名列表, 字段数据列表)
    (
        "住院病案列表视图CMS_V_BALB",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("ID", "bigint", "Y", "主键，自增序列"),
            ("RELATION_FIELD", "varchar(64)", "Y", "单次住院唯一标识，贯穿整份病案首页各业务环节，作为主键关联住院手术、会诊、不良事件等业务表"),
            ("PATIENT_ID", "varchar(64)", "Y", "患者院内唯一标识，与HIS系统Patient Master索引一致"),
            ("PATIENT_NAME", "varchar(64)", "Y", "患者姓名，须与有效身份证件一致"),
            ("SEX_CODE", "varchar(10)", "Y", "患者性别代码：1=男 2=女 0=未明确"),
            ("AGE", "varchar(20)", "Y", "患者年龄，不满1周岁格式X个月，新生儿X天"),
            ("BIRTH_DATE", "date", "N", "患者出生日期，格式YYYY-MM-DD"),
            ("NATIONALITY_CODE", "varchar(10)", "N", "民族代码，GB/T 3304-2013"),
            ("MARITAL_CODE", "varchar(10)", "N", "婚姻状况代码，WS/T 305-2010：1=未婚 2=已婚 3=离异 4=丧偶 9=不详"),
            ("OCCUPATION_CODE", "varchar(20)", "N", "职业类别代码，GB/T 6565"),
            ("WORKPLACE", "varchar(200)", "N", "工作单位全称"),
            ("ADDRESS", "varchar(500)", "N", "患者现住址，精确到门牌号"),
            ("POSTAL_CODE", "varchar(20)", "N", "邮政编码，6位数字"),
            ("ID_TYPE_CODE", "varchar(10)", "Y", "证件类型代码：01=身份证 02=护照 03=军官证 04=户口本 99=其他"),
            ("ID_NO", "varchar(64)", "Y", "证件号码，加密存储"),
            ("PHONE", "varchar(32)", "N", "患者联系电话"),
            ("EMERGENCY_CONTACT", "varchar(64)", "N", "紧急联系人姓名"),
            ("EMERGENCY_PHONE", "varchar(32)", "N", "紧急联系人电话"),
            ("INSURED_TYPE", "varchar(20)", "Y", "医保结算人员类别代码"),
            ("INSUPLC_ADMDCODE", "varchar(20)", "Y", "参保地区划代码，GB/T 2260"),
            ("BRYBLX", "varchar(20)", "Y", "病人入院医保类型"),
            ("CYB", "varchar(20)", "Y", "病人出院医保类型"),
            ("MED_TYPE", "varchar(10)", "Y", "住院医疗类型代码：1=普通住院 2=急诊抢救留观住院 3=入院不足24小时住院 9=其他"),
            ("ADMISSION_STATUS", "varchar(10)", "Y", "入院病情代码：1=清净 2=污染 3=感染 4=严重感染"),
            ("ADMIT_WAY_CODE", "varchar(10)", "Y", "入院途径代码：1=门诊入院 2=急诊入院 3=转入 4=分娩 9=其他"),
            ("RYTJ", "varchar(20)", "Y", "入院途径（中文描述）"),
            ("ADMIT_DIAG_MAIN", "varchar(500)", "Y", "入院诊断主要诊断名称"),
            ("ADMIT_DIAG_CODE", "varchar(20)", "Y", "入院诊断主要诊断ICD-10编码"),
            ("DISCHARGE_DIAG_MAIN", "varchar(500)", "Y", "出院主要诊断名称"),
            ("DISCHARGE_DIAG_MAIN_CODE", "varchar(20)", "Y", "出院主要诊断ICD-10编码"),
            ("DISCHARGE_DIAG_OTHER_1", "varchar(500)", "N", "出院其他诊断第1条"),
            ("DISCHARGE_DIAG_OTHER_1_CODE", "varchar(20)", "N", "出院其他诊断第1条ICD-10编码"),
            ("DISCHARGE_DIAG_OTHER_2", "varchar(500)", "N", "出院其他诊断第2条"),
            ("DISCHARGE_DIAG_OTHER_2_CODE", "varchar(20)", "N", "出院其他诊断第2条ICD-10编码"),
            ("DISCHARGE_DIAG_OTHER_3", "varchar(500)", "N", "出院其他诊断第3条"),
            ("DISCHARGE_DIAG_OTHER_3_CODE", "varchar(20)", "N", "出院其他诊断第3条ICD-10编码"),
            ("OPERATION_NAME_1", "varchar(500)", "N", "住院手术操作名称第1台次"),
            ("OPERATION_CODE_1", "varchar(20)", "N", "第1台次手术ICD-9-CM-3编码"),
            ("OPERATION_NAME_2", "varchar(500)", "N", "第2台次手术名称"),
            ("OPERATION_CODE_2", "varchar(20)", "N", "第2台次手术编码"),
            ("DISCHARGE_WAY_CODE", "varchar(10)", "Y", "出院方式代码：1=治愈 2=好转 3=未愈 4=转院 5=回家疗养 6=死亡 9=其他"),
            ("CYKB", "varchar(20)", "Y", "出院标准科别代码"),
            ("RYKB", "varchar(20)", "Y", "入院标准科别代码"),
            ("ADMIT_DATE", "datetime", "Y", "入院日期时间"),
            ("DISCHARGE_DATE", "datetime", "Y", "出院日期时间"),
            ("LENGTH_OF_STAY", "number", "Y", "住院总天数"),
            ("ADMIT_DEPT_CODE", "varchar(20)", "Y", "入院科室代码"),
            ("DISCHARGE_DEPT_CODE", "varchar(20)", "Y", "出院科室代码"),
            ("WARD_NO", "varchar(20)", "N", "病区编号"),
            ("BED_NO", "varchar(20)", "N", "床位号"),
            ("MASTER_DIAG_DOCTOR_CODE", "varchar(20)", "Y", "主治医师代码"),
            ("MASTER_DIAG_DOCTOR_NAME", "varchar(64)", "Y", "主治医师姓名"),
            ("ASSISTANT_DOCTOR_CODE", "varchar(20)", "N", "助手医师代码"),
            ("ASSISTANT_DOCTOR_NAME", "varchar(64)", "N", "助手医师姓名"),
            ("RESIDENT_DOCTOR_CODE", "varchar(20)", "N", "住院医师代码"),
            ("RESIDENT_DOCTOR_NAME", "varchar(64)", "N", "住院医师姓名"),
            ("ZRHS_BH", "varchar(20)", "N", "责任护士院内编号"),
            ("ZRHS", "varchar(64)", "N", "责任护士姓名"),
            ("NURSING_LEVEL_CODE", "varchar(10)", "N", "护理级别代码：1=特级 2=一级 3=二级 4=三级"),
            ("FEEDING_MODE_CODE", "varchar(10)", "N", "进食方式代码"),
            ("PAIN_SCORE", "number", "N", "疼痛评分（0-10分）"),
            ("FALL_RISK_SCORE", "number", "N", "跌倒/坠床风险评估评分"),
            ("PRESSURE_INJURY_RISK", "number", "N", "压疮风险评分（Braden）"),
            ("HOSPITAL_COST_TOTAL", "number", "Y", "住院总费用（元）"),
            ("MEDICATION_COST", "number", "N", "药品费用合计（元）"),
            ("EXAM_COST", "number", "N", "检查费用合计（元）"),
            ("TREATMENT_COST", "number", "N", "治疗费用合计（元）"),
            ("NURSING_COST", "number", "N", "护理费用合计（元）"),
            ("TCZFJE", "number", "Y", "统筹支付金额（元）"),
            ("PSN_PAY", "number", "N", "个人自付金额（元）"),
            ("SELF_PAY", "number", "N", "完全自费金额（元）"),
            ("PSN_NO", "varchar(64)", "Y", "医保结算人员编号"),
            ("SETL_ID", "varchar(64)", "Y", "医保结算ID"),
            ("SETL_TIME", "datetime", "Y", "患者结算时间"),
            ("MDTRT_ID", "varchar(64)", "Y", "患者就诊ID"),
            ("INSUTYPE", "varchar(20)", "Y", "险种类型代码"),
            ("INSPAYSUM", "number", "N", "医保报销总额（元）"),
            ("INSUPAY_CHARGESUM", "number", "N", "医保统筹支付费用总额（元）"),
            ("ACSION_TYPE_CODE", "varchar(10)", "N", "转科/转院类型代码"),
            ("RE_ADMISSION_FLAG", "varchar(10)", "N", "是否再次住院标识"),
            ("DEATH_FLAG", "varchar(10)", "N", "死亡标识"),
            ("DEATH_DATE", "datetime", "N", "死亡日期时间"),
            ("DEATH_CAUSE_CODE", "varchar(20)", "N", "死亡原因ICD-10编码"),
            ("PHYSICIAN_SIGNATURE_TIME", "datetime", "N", "主治医师电子签名时间"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源系统标识"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "住院手术视图CMS_V_OPER_HG",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("ID", "bigint", "Y", "主键"),
            ("RELATION_FIELD", "varchar(64)", "Y", "关联病案首页的单次住院唯一标识"),
            ("PATIENT_ID", "varchar(64)", "Y", "患者院内唯一标识"),
            ("OPER_NAME", "varchar(500)", "Y", "手术操作名称"),
            ("OPER_CODE", "varchar(20)", "Y", "手术ICD-9-CM-3编码"),
            ("OPER_CLASS_CODE", "varchar(10)", "Y", "手术分级代码：1=四级 2=三级 3=二级 4=一级 9=其他"),
            ("OPER_TYPE_CODE", "varchar(10)", "Y", "手术类型代码：1=开放性 2=腔镜 3=介入 4=内镜 9=其他"),
            ("OPER_ACCESS_CODE", "varchar(10)", "N", "手术入路方式代码"),
            ("OPER_DURATION_HOURS", "number", "Y", "手术时长（小时）"),
            ("DATA_TYPE", "varchar(10)", "Y", "手术数据来源：1=住院手术 2=门诊手术 3=治疗性操作"),
            ("OPER_DOC_CODE", "varchar(20)", "Y", "术者代码"),
            ("OPER_DOC_NAME", "varchar(64)", "Y", "术者姓名"),
            ("FIRST_ASS_CODE", "varchar(20)", "N", "第一助手代码"),
            ("FIRST_ASS_NAME", "varchar(64)", "N", "第一助手姓名"),
            ("SECOND_ASS_CODE", "varchar(20)", "N", "第二助手代码"),
            ("SECOND_ASS_NAME", "varchar(64)", "N", "第二助手姓名"),
            ("THIRD_ASS_NAME", "varchar(64)", "N", "第三助手姓名"),
            ("ANESTHESIA_TYPE_CODE", "varchar(10)", "Y", "麻醉方式代码：1=局部 2=椎管内 3=全身 4=复合 9=其他"),
            ("ANESTHESIA_TYPE", "varchar(50)", "Y", "麻醉方式（中文）"),
            ("ANESTHESIA_DOC_CODE", "varchar(20)", "N", "麻醉医师代码"),
            ("ANESTHESIA_DOC_NAME", "varchar(64)", "N", "麻醉医师姓名"),
            ("ANESTHESIA_LEVEL_CODE", "varchar(10)", "Y", "ASA麻醉分级：I-V"),
            ("ANESTHESIA_LEVEL", "varchar(20)", "Y", "麻醉分级（中文）"),
            ("INCISION_CLASS_CODE", "varchar(10)", "Y", "切口等级：I=清洁 II=清洁-污染 III=污染 IV=感染"),
            ("INCISION_CLASS", "varchar(20)", "Y", "切口等级（中文）"),
            ("HEALING_CODE", "varchar(10)", "Y", "切口愈合类别：A=甲级 B=乙级 C=丙级"),
            ("HEALING", "varchar(20)", "Y", "切口愈合类别（中文）"),
            ("HEALING_COMBINED", "varchar(10)", "Y", "切口等级加愈合类别组合"),
            ("ZQSS", "varchar(10)", "Y", "是否择期手术"),
            ("EMERGENT_FLAG", "varchar(10)", "N", "急诊手术标识"),
            ("NEW_SURGERY_FLAG", "varchar(10)", "N", "新开展手术标识"),
            ("OPER_SEQ", "varchar(10)", "Y", "手术顺位编号"),
            ("OPER_START_TIME", "datetime", "Y", "手术开始时间"),
            ("OPER_END_TIME", "datetime", "Y", "手术结束时间"),
            ("ANES_START_TIME", "datetime", "N", "麻醉开始时间"),
            ("ANES_END_TIME", "datetime", "N", "麻醉结束时间"),
            ("INCISION_START_TIME", "datetime", "N", "切皮时间"),
            ("INCISION_END_TIME", "datetime", "N", "缝合开始时间"),
            ("BLEEDING_VOLUME", "number", "N", "术中出血量（ml）"),
            ("TRANSFUSION_VOLUME", "number", "N", "术中输血量（ml）"),
            ("URINE_VOLUME", "number", "N", "术中尿量（ml）"),
            ("OPER_SITE_CODE", "varchar(50)", "N", "手术部位代码（SNOMED CT）"),
            ("OPER_SITE", "varchar(100)", "N", "手术部位中文描述"),
            ("PATH_SPECIMEN_FLAG", "varchar(10)", "N", "是否送病理标本"),
            ("PATH_SPECIMEN_TYPE", "varchar(100)", "N", "病理标本类型"),
            ("UNEXPECTED_FINDING_FLAG", "varchar(10)", "N", "术中发现意外情况标识"),
            ("UNEXPECTED_FINDING_DESC", "varchar(500)", "N", "意外情况描述"),
            ("TRANSFUSION_INDICATED", "varchar(10)", "N", "输血指征是否符合规范"),
            ("ANTIBIOTIC_PROPHYLAXIS", "varchar(10)", "N", "预防性抗菌药物使用情况"),
            ("ANTIBIOTIC_NAME", "varchar(100)", "N", "预防用抗菌药物名称"),
            ("ANTIBIOTIC_ADMIN_TIME", "datetime", "N", "预防用药给药时间"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源：OR/EMR/HIS"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "会诊数据视图CMS_V_CONSULT",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("ID", "bigint", "Y", "主键"),
            ("CONSULT_NO", "varchar(32)", "Y", "会诊单号，全院唯一"),
            ("TYPE", "varchar(32)", "Y", "会诊类型：院内/院外/多学科"),
            ("APPLY_DEPT_ID", "bigint", "Y", "申请科室ID，关联department表"),
            ("APPLY_DEPT_NAME", "varchar(128)", "Y", "申请科室名称"),
            ("TARGET_DEPT_ID", "bigint", "N", "被申请科室ID"),
            ("TARGET_DEPT_NAME", "varchar(128)", "N", "被申请科室名称"),
            ("APPLICANT_ID", "bigint", "Y", "申请人医师ID，关联sys_user表"),
            ("APPLICANT_NAME", "varchar(64)", "Y", "申请人医师姓名"),
            ("TARGET_PHYSICIAN_ID", "bigint", "N", "受邀会诊医师ID，关联physician表"),
            ("TARGET_PHYSICIAN_NAME", "varchar(64)", "N", "受邀会诊医师姓名"),
            ("CONSULT_REASON", "text", "Y", "会诊理由"),
            ("CONSULT_TYPE", "varchar(64)", "N", "会诊类型描述"),
            ("REQUIRED_TIME", "timestamptz", "N", "要求完成时间"),
            ("STATUS", "smallint", "Y", "会诊状态：0待审批1已同意2已拒绝3已完成4已取消"),
            ("APPROVE_COMMENT", "text", "N", "审批意见"),
            ("CONSULT_OPINION", "text", "Y", "会诊意见"),
            ("CONSULTED_AT", "timestamptz", "N", "实际会诊时间"),
            ("SMS_NOTIFIED", "smallint", "N", "是否短信通知"),
            ("ORG_ID", "bigint", "N", "机构ID"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "医师资质视图CMS_V_PHYSICIAN",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("ID", "bigint", "Y", "主键"),
            ("PHYSICIAN_CODE", "varchar(32)", "Y", "医师院内唯一编码，全局唯一"),
            ("NAME", "varchar(64)", "Y", "医师真实姓名"),
            ("GENDER", "smallint", "Y", "性别：1=男 2=女"),
            ("BIRTH_DATE", "date", "N", "出生日期"),
            ("PRACTITIONER_NO", "varchar(32)", "Y", "执业医师证号，唯一"),
            ("TITLE_CODE", "varchar(16)", "N", "职称代码"),
            ("TITLE_NAME", "varchar(64)", "N", "职称名称"),
            ("PRACTICE_CATEGORY", "varchar(16)", "N", "执业类别：临床/口腔/中医/公卫"),
            ("PRACTICE_SCOPE", "varchar(256)", "N", "执业范围"),
            ("PRACTICE_LOCATION", "varchar(128)", "N", "执业地点"),
            ("PHOTO_URL", "varchar(256)", "N", "医师照片URL"),
            ("DEPT_ID", "bigint", "N", "所属科室ID"),
            ("DEPT_CODE", "varchar(32)", "N", "所属科室代码"),
            ("DEPT_NAME", "varchar(128)", "N", "所属科室名称"),
            ("DEPT_CATEGORY", "varchar(32)", "N", "科室类别"),
            ("STATUS", "smallint", "Y", "在职状态：1=在岗 2=离职"),
            ("HIRE_DATE", "date", "Y", "入职日期"),
            ("LEAVE_DATE", "date", "N", "离职日期"),
            ("ACTIVE_CREDENTIAL_COUNT", "integer", "N", "有效资质数量（视图聚合）"),
            ("TITLE_CHANGE_COUNT_THIS_YEAR", "bigint", "N", "当年职称变动次数（视图聚合）"),
            ("ORG_ID", "bigint", "N", "机构ID"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "排班数据视图CMS_V_SCHEDULE",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("ID", "bigint", "Y", "主键"),
            ("PHYSICIAN_ID", "bigint", "Y", "排班医师ID"),
            ("PHYSICIAN_NAME", "varchar(64)", "Y", "排班医师姓名（冗余）"),
            ("DEPT_ID", "bigint", "N", "所属科室ID"),
            ("DEPT_NAME", "varchar(128)", "N", "所属科室名称"),
            ("SCHEDULE_DATE", "date", "Y", "排班日期"),
            ("SHIFT_TYPE", "varchar(32)", "Y", "班次类型：早班/午班/夜班/值班/休班/病假/事假"),
            ("STATUS", "smallint", "Y", "排班状态"),
            ("SUBSTITUTE_ID", "bigint", "N", "替班医师ID"),
            ("SUBSTITUTE_NAME", "varchar(64)", "N", "替班医师姓名"),
            ("REMARK", "varchar(256)", "N", "备注"),
            ("ORG_ID", "bigint", "N", "机构ID"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "不良事件视图CMS_V_INCIDENT",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("ID", "bigint", "Y", "主键"),
            ("REPORT_NO", "varchar(32)", "Y", "事件编号，全院唯一"),
            ("REPORTER_ID", "bigint", "Y", "上报人ID（匿名=-1）"),
            ("REPORTER_NAME", "varchar(64)", "Y", "上报人姓名"),
            ("PHYSICIAN_ID", "bigint", "N", "关联医师ID"),
            ("DEPT_ID", "bigint", "Y", "上报科室ID"),
            ("DEPT_NAME", "varchar(128)", "Y", "上报科室名称"),
            ("INCIDENT_TYPE", "varchar(32)", "Y", "事件类型"),
            ("INCIDENT_LEVEL", "smallint", "Y", "事件级别：I-IV级"),
            ("OCCUR_TIME", "timestamptz", "Y", "事件发生时间"),
            ("DESCRIPTION", "text", "Y", "事件描述"),
            ("PATIENT_INFLUENCE", "text", "N", "对患者影响"),
            ("IMMEDIATE_MEASURE", "text", "N", "即时处理措施"),
            ("STATUS", "smallint", "Y", "处理状态：0待上报1已确认2调查中3待整改4已整改5已关闭"),
            ("INVESTIGATOR_ID", "bigint", "N", "调查人ID"),
            ("INVESTIGATION_RESULT", "text", "N", "调查结论"),
            ("ROOT_CAUSE", "text", "N", "根因分析"),
            ("RECTIFICATION_PLAN", "text", "N", "整改措施"),
            ("RECTIFIED_AT", "timestamptz", "N", "整改完成时间"),
            ("IS_ANONYMOUS", "smallint", "N", "是否匿名上报"),
            ("ORG_ID", "bigint", "N", "机构ID"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "核心制度执行视图CMS_V_CORESYS",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("ID", "bigint", "Y", "主键"),
            ("SYSTEM_CODE", "varchar(16)", "Y", "制度编码，国家卫健委标准编码"),
            ("SYSTEM_NAME", "varchar(128)", "Y", "制度名称，18项核心制度之一"),
            ("CATEGORY", "varchar(64)", "Y", "制度类别"),
            ("DESCRIPTION", "text", "N", "制度描述"),
            ("CHECK_ITEMS", "jsonb", "N", "核查项目清单（JSON）"),
            ("REQUIRED_FIELDS", "varchar(512)", "N", "必填字段列表"),
            ("EXEC_DATE", "date", "Y", "执行日期"),
            ("EXECUTOR_ID", "bigint", "Y", "执行医师ID"),
            ("EXECUTOR_NAME", "varchar(64)", "Y", "执行医师姓名"),
            ("DEPT_ID", "bigint", "Y", "执行科室ID"),
            ("DEPT_NAME", "varchar(128)", "Y", "执行科室名称"),
            ("PATIENT_ID", "bigint", "N", "关联患者ID"),
            ("RELATION_FIELD", "varchar(64)", "N", "关联病案首页标识"),
            ("COMPLETION_RATE", "numeric(10,2)", "Y", "制度执行完成率（0-100）"),
            ("DEFICIENCY_COUNT", "integer", "N", "存在问题次数"),
            ("ISSUES", "text", "N", "存在问题详情"),
            ("STATUS", "smallint", "N", "执行状态"),
            ("REMARK", "varchar(512)", "N", "备注"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源系统"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "MDT会诊视图CMS_V_MDT",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("ID", "bigint", "Y", "主键"),
            ("MDT_NO", "varchar(32)", "Y", "MDT编号，全院唯一"),
            ("TITLE", "varchar(256)", "Y", "MDT讨论标题"),
            ("DISEASE_DIAG", "varchar(512)", "N", "疾病诊断"),
            ("CHIEF_COMPLAINT", "text", "N", "主诉"),
            ("CONSULT_PURPOSE", "text", "N", "会诊目的"),
            ("APPLY_DEPT_ID", "bigint", "Y", "申请科室ID"),
            ("APPLY_DEPT_NAME", "varchar(128)", "Y", "申请科室名称"),
            ("APPLICANT_ID", "bigint", "Y", "申请人ID"),
            ("APPLICANT_NAME", "varchar(64)", "Y", "申请人姓名"),
            ("APPLY_REASON", "text", "Y", "申请理由"),
            ("REQUIRED_DEPARTMENTS", "jsonb", "N", "要求参与科室列表（JSON）"),
            ("SCHEDULED_TIME", "timestamptz", "Y", "计划开始时间"),
            ("ACTUAL_TIME", "timestamptz", "N", "实际开始时间"),
            ("LOCATION", "varchar(128)", "Y", "讨论地点"),
            ("STATUS", "smallint", "Y", "状态：0待申请1待审批2已拒绝3已确认4已完成5已取消"),
            ("CONCLUSION", "text", "Y", "MDT结论"),
            ("FOLLOW_UP_PLAN", "text", "N", "随访计划"),
            ("PARTICIPANT_COUNT", "integer", "Y", "参与医师人数"),
            ("PARTICIPANT_DEPTS", "varchar(500)", "N", "参与科室列表（逗号分隔）"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源系统"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "培训考试视图CMS_V_TRAINING",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("EXAM_NO", "varchar(32)", "Y", "考试编号，全院唯一"),
            ("EXAM_TYPE", "varchar(20)", "Y", "考试类型：岗前/年度考核/专项技能/职称晋升/法律法规"),
            ("TITLE", "varchar(200)", "Y", "考试标题"),
            ("COURSE_ID", "bigint", "Y", "关联课程ID"),
            ("COURSE_NAME", "varchar(256)", "Y", "课程名称"),
            ("PARTICIPANT_ID", "bigint", "Y", "考生ID"),
            ("PARTICIPANT_NAME", "varchar(64)", "Y", "考生姓名"),
            ("PARTICIPANT_DEPT_ID", "bigint", "Y", "考生科室ID"),
            ("PARTICIPANT_DEPT_NAME", "varchar(128)", "Y", "考生科室名称"),
            ("TOTAL_SCORE", "smallint", "Y", "考试总分"),
            ("PASSING_SCORE", "smallint", "Y", "合格分数线"),
            ("SCORE", "smallint", "Y", "考生实际得分"),
            ("PASSED", "smallint", "Y", "是否通过：1=通过 0=未通过"),
            ("SUBMITTED_TIME", "timestamptz", "Y", "提交时间"),
            ("EXAM_DURATION_MIN", "integer", "N", "考试用时（分钟）"),
            ("QUESTION_COUNT", "integer", "N", "试卷总题数"),
            ("CORRECT_COUNT", "integer", "N", "答对题数"),
            ("ERROR_RATE", "numeric(5,2)", "N", "错误率（百分比）"),
            ("ATTENDANCE_MODE", "varchar(20)", "N", "参考方式：现场/在线/混合"),
            ("RETAKE_COUNT", "integer", "N", "补考次数"),
            ("CERTIFICATE_ISSUED", "smallint", "N", "是否颁发证书"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源系统"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "质量指标视图CMS_V_METRIC",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("METRIC_CODE", "varchar(32)", "Y", "指标编码，全局唯一"),
            ("METRIC_NAME", "varchar(128)", "Y", "指标名称"),
            ("METRIC_GROUP", "varchar(64)", "Y", "指标分组"),
            ("DEFINITION", "text", "Y", "指标定义"),
            ("CALCULATION_FORMULA", "text", "Y", "计算公式"),
            ("DATA_SOURCE", "varchar(128)", "N", "数据来源"),
            ("UNIT", "varchar(16)", "Y", "计量单位：%次天元人无"),
            ("DIRECTION", "varchar(20)", "Y", "导向：越高越好/越低越好/适中"),
            ("TARGET_VALUE", "numeric(10,2)", "N", "目标值"),
            ("WARNING_LOW", "numeric(10,2)", "N", "预警下限"),
            ("WARNING_HIGH", "numeric(10,2)", "N", "预警上限"),
            ("WEIGHT", "numeric(5,2)", "Y", "权重"),
            ("REFRESH_CYCLE", "varchar(16)", "Y", "刷新周期：realtime/daily/monthly/quarterly/yearly"),
            ("IS_ACTIVE", "smallint", "Y", "是否启用"),
            ("PERIOD", "varchar(20)", "Y", "统计周期"),
            ("PERIOD_START", "date", "N", "统计周期起始日期"),
            ("PERIOD_END", "date", "N", "统计周期截止日期"),
            ("LATEST_VALUE", "numeric(12,4)", "Y", "当前值"),
            ("BASELINE_VALUE", "numeric(12,4)", "N", "基线值"),
            ("COMPARE_RESULT", "smallint", "N", "对比结果：1=达标 2=预警 3=不达标"),
            ("TREND_FLAG", "varchar(10)", "N", "趋势标识：改善/恶化/持平"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源系统"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
]


def build_workbook():
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    rows_per_topic = []

    for sheet_name, headers, fields in TOPICS:
        ws = wb.create_sheet(title=sheet_name)

        # 写入表头
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
            cell.alignment = HEADER_ALIGN
            cell.border = THIN_BORDER

        # 写入字段数据
        for row_idx, field in enumerate(fields, start=2):
            for col_idx, value in enumerate(field, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.font = CELL_FONT
                cell.border = THIN_BORDER
                cell.alignment = CELL_ALIGN_LEFT if col_idx == 4 else CELL_ALIGN_CENTER
                if row_idx % 2 == 0:
                    cell.fill = ALT_FILL

        # 设置列宽
        col_widths = [36, 16, 12, 80]
        for col_idx, width in enumerate(col_widths, start=1):
            ws.column_dimensions[get_column_letter(col_idx)].width = width

        # 冻结首行
        ws.freeze_panes = "A2"

        rows_per_topic.append((sheet_name, len(headers), len(fields)))

    return wb, rows_per_topic


def main():
    wb, info = build_workbook()
    output_path = f"{OUTPUT_DIR}/第三方数据对接规范.xlsx"
    wb.save(output_path)
    print(f"已生成: {output_path}")
    for sheet_name, header_count, field_count in info:
        print(f"  [{sheet_name}] 表头{header_count}列 / 字段{field_count}条")


if __name__ == "__main__":
    main()
