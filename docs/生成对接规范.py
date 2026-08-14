#!/usr/bin/env python3
"""
第三方数据对接规范生成器
生成10个Excel对接文档，每个Sheet为单一主题的数据字段清单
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


# ─── 字段数据定义 ────────────────────────────────────────────────────────────

TOPICS = [
    # (sheet名, 列名列表, 字段数据列表)
    (
        "住院病案列表视图CMS_V_BALB",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("RELATION_FIELD", "varchar(64)", "Y", "单次住院唯一标识，贯穿整份病案首页各业务环节，作为主键关联住院手术、会诊、不良事件等业务表"),
            ("PATIENT_ID", "varchar(64)", "Y", "患者院内唯一标识，与HIS系统Patient Master索引一致，用于跨系统患者身份识别"),
            ("PATIENT_NAME", "varchar(64)", "Y", "患者姓名，须与有效身份证件一致，支持多音字及生僻字"),
            ("SEX_CODE", "varchar(10)", "Y", "患者性别代码，采用国家标准代码集：1=男 2=女 0=未明确"),
            ("AGE", "varchar(20)", "Y", "患者年龄，按实际周岁显示；不满1周岁的格式为X个月；新生儿格式为X天"),
            ("BIRTH_DATE", "datetime", "N", "患者出生日期，格式YYYY-MM-DD；未知时填0000-00-00"),
            ("NATIONALITY_CODE", "varchar(10)", "N", "民族代码，采用GB/T 3304-2013国家标准代码"),
            ("MARITAL_CODE", "varchar(10)", "N", "婚姻状况代码，参考WS/T 305-2010标准：1=未婚 2=已婚 3=离异 4=丧偶 9=不详"),
            ("OCCUPATION_CODE", "varchar(20)", "N", "职业类别代码，参考GB/T 6565标准；无业/学生填其他"),
            ("WORKPLACE", "varchar(200)", "N", "工作单位全称，无单位时填无；学生填学校全称"),
            ("ADDRESS", "varchar(500)", "N", "患者现住址，须精确到门牌号，格式：省市区街道门牌"),
            ("POSTAL_CODE", "varchar(20)", "N", "邮政编码，6位数字，无法确认时留空"),
            ("ID_TYPE_CODE", "varchar(10)", "Y", "证件类型代码：01=身份证 02=护照 03=军官证 04=户口本 99=其他"),
            ("ID_NO", "varchar(64)", "Y", "证件号码，身份证号18位；护照/军官证按实际位数录入"),
            ("PHONE", "varchar(32)", "N", "患者联系电话，支持固话与手机号；多个电话用分号分隔"),
            ("EMERGENCY_CONTACT", "varchar(64)", "N", "紧急联系人姓名，填写除患者本人外的第一联系人"),
            ("EMERGENCY_PHONE", "varchar(32)", "N", "紧急联系人电话"),
            ("INSURED_TYPE", "varchar(20)", "Y", "医保结算人员类别代码，参考国家医保局标准：1=职工基本医保 2=城乡居民医保 3=自费 99=其他"),
            ("INSUPLC_ADMDCODE", "varchar(20)", "Y", "参保地区划代码，采用GB/T 2260行政区划代码，精确到地市级别（6位）"),
            ("BRYBLX", "varchar(20)", "Y", "病人入院医保类型，与住院登记时录入的医保类型一致，反映患者入院时的保险状态"),
            ("CYB", "varchar(20)", "Y", "病人出院医保类型，记录患者最终结算时使用的医保类型，可能与入院时不同"),
            ("MED_TYPE", "varchar(10)", "Y", "住院医疗类型代码：1=普通住院 2=急诊抢救留观住院 3=入院不足24小时住院 9=其他"),
            ("ADMISSION_STATUS", "varchar(10)", "Y", "入院病情代码：1=清净 2=污染 3=感染 4=严重感染；反映入院时污染状态"),
            ("ADMIT_WAY_CODE", "varchar(10)", "Y", "入院途径代码：1=门诊入院 2=急诊入院 3=转入 4=分娩 9=其他"),
            ("RYTJ", "varchar(20)", "Y", "入院途径（中文描述），与ADMIT_WAY_CODE对应，便于人工识别"),
            ("ADMIT_DIAG_MAIN", "varchar(500)", "Y", "入院诊断主要诊断名称，须与ICD-10编码对照表中诊断名称完全一致"),
            ("ADMIT_DIAG_CODE", "varchar(20)", "Y", "入院诊断主要诊断ICD-10编码，10位标准格式（如J18.900）"),
            ("DISCHARGE_DIAG_MAIN", "varchar(500)", "Y", "出院主要诊断名称，为本次住院治疗后最终确诊的疾病，须与ICD-10编码匹配"),
            ("DISCHARGE_DIAG_MAIN_CODE", "varchar(20)", "Y", "出院主要诊断ICD-10编码，必填项，用于DRG/DIP分组判断"),
            ("DISCHARGE_DIAG_OTHER_1", "varchar(500)", "N", "出院其他诊断第1条，反映住院期间合并症或并发症"),
            ("DISCHARGE_DIAG_OTHER_1_CODE", "varchar(20)", "N", "出院其他诊断第1条ICD-10编码"),
            ("DISCHARGE_DIAG_OTHER_2", "varchar(500)", "N", "出院其他诊断第2条"),
            ("DISCHARGE_DIAG_OTHER_2_CODE", "varchar(20)", "N", "出院其他诊断第2条ICD-10编码"),
            ("DISCHARGE_DIAG_OTHER_3", "varchar(500)", "N", "出院其他诊断第3条"),
            ("DISCHARGE_DIAG_OTHER_3_CODE", "varchar(20)", "N", "出院其他诊断第3条ICD-10编码"),
            ("OPERATION_NAME_1", "varchar(500)", "N", "住院手术操作名称第1台次，须使用临床操作术语标准名称，避免缩写"),
            ("OPERATION_CODE_1", "varchar(20)", "N", "第1台次手术ICD-9-CM-3操作编码"),
            ("OPERATION_NAME_2", "varchar(500)", "N", "第2台次手术名称（可选，最多填报4条）"),
            ("OPERATION_CODE_2", "varchar(20)", "N", "第2台次手术编码"),
            ("DISCHARGE_WAY_CODE", "varchar(10)", "Y", "出院方式代码：1=治愈 2=好转 3=未愈 4=转院 5=回家疗养 6=死亡 9=其他"),
            ("CYKB", "varchar(20)", "Y", "出院标准科别代码，采用国家卫健委标准科室代码（6位），标识患者最终离开时的科室"),
            ("RYKB", "varchar(20)", "Y", "入院标准科别代码，采用国家卫健委标准科室代码（6位），标识患者首次入院科室"),
            ("ADMIT_DATE", "datetime", "Y", "患者入院日期时间，精确到分钟，格式YYYY-MM-DD HH:MM:SS"),
            ("DISCHARGE_DATE", "datetime", "Y", "患者出院日期时间，格式同上；死亡患者填死亡时间"),
            ("LENGTH_OF_STAY", "number", "Y", "住院总天数，按出院日减入院日计算；当日入院当日出院计1天"),
            ("ADMIT_DEPT_CODE", "varchar(20)", "Y", "入院科室代码，采用院内科室统一编码体系"),
            ("DISCHARGE_DEPT_CODE", "varchar(20)", "Y", "出院科室代码，同入院科室代码编码体系"),
            ("WARD_NO", "varchar(20)", "N", "患者所在病区编号，如外科三区"),
            ("BED_NO", "varchar(20)", "N", "患者床位号，如3床"),
            ("MASTER_DIAG_DOCTOR_CODE", "varchar(20)", "Y", "主治/首诊医师代码，即负责该病例医疗质量的主体医师"),
            ("MASTER_DIAG_DOCTOR_NAME", "varchar(64)", "Y", "主治/首诊医师姓名"),
            ("ASSISTANT_DOCTOR_CODE", "varchar(20)", "N", "助手医师代码，配合主治完成诊疗工作的医师"),
            ("ASSISTANT_DOCTOR_NAME", "varchar(64)", "N", "助手医师姓名"),
            ("RESIDENT_DOCTOR_CODE", "varchar(20)", "N", "住院医师代码，具体执行病历书写和日常查房的医师"),
            ("RESIDENT_DOCTOR_NAME", "varchar(64)", "N", "住院医师姓名"),
            ("ZRHS_BH", "varchar(20)", "N", "责任护士院内编号，用于关联护理模块数据"),
            ("ZRHS", "varchar(64)", "N", "责任护士姓名，负责该患者日常护理工作的注册护士"),
            ("NURSING_LEVEL_CODE", "varchar(10)", "N", "护理级别代码：1=特级护理 2=一级护理 3=二级护理 4=三级护理"),
            ("FEEDING_MODE_CODE", "varchar(10)", "N", "进食方式代码：1=正常饮食 2=鼻饲 3=静脉营养 9=其他"),
            ("PAIN_SCORE", "number", "N", "疼痛评分（0-10分），入院时评估值，>=4分需记录疼痛干预措施"),
            ("FALL_RISK_SCORE", "number", "N", "跌倒/坠床风险评估评分，采用院内标准化量表（如Morse评分）"),
            ("PRESSURE_INJURY_RISK", "number", "N", "压疮风险评分，采用Braden评分或其他院内标准量表"),
            ("HOSPITAL_COST_TOTAL", "number", "Y", "住院总费用（元），含药品费、检查费、治疗费、手术费等全部费用"),
            ("MEDICATION_COST", "number", "N", "药品费用合计（元），含西药、中成药、中草药费用"),
            ("EXAM_COST", "number", "N", "检查费用合计（元），含检验、影像、病理、功能检查等"),
            ("TREATMENT_COST", "number", "N", "治疗费用合计（元），含手术、理疗、康复、中医治疗等"),
            ("NURSING_COST", "number", "N", "护理费用合计（元）"),
            ("TCZFJE", "number", "Y", "统筹支付金额（元），医保统筹基金实际支付部分，用于医保结算分析"),
            ("PSN_PAY", "number", "N", "个人自付金额（元），医保报销后个人承担部分"),
            ("SELF_PAY", "number", "N", "完全自费金额（元），不在医保目录内的费用"),
            ("PSN_NO", "varchar(64)", "Y", "医保结算人员编号，国家医保局统一分配的个人医保识别码"),
            ("SETL_ID", "varchar(64)", "Y", "医保结算ID，本次住院医保结算的唯一标识，可用于对账"),
            ("SETL_TIME", "datetime", "Y", "患者结算时间，精确到秒，用于统计结算时效指标"),
            ("MDTRT_ID", "varchar(64)", "Y", "患者就诊ID，医保平台统一分配的就诊流水号"),
            ("INSUTYPE", "varchar(20)", "Y", "险种类型代码，国家医保局标准：01=城镇职工 02=城乡居民 03=公务员补贴 99=其他"),
            ("INSPAYSUM", "number", "N", "医保报销总额（元），统筹基金+个人账户支付的总和"),
            ("INSUPAY_CHARGESUM", "number", "N", "医保统筹支付费用总额（元）"),
            ("ACSION_TYPE_CODE", "varchar(10)", "N", "转科/转院类型代码：1=科室间转科 2=院内转科 3=出院转院 9=其他"),
            ("RE_ADMISSION_FLAG", "varchar(10)", "N", "是否再次住院标识：1=是 0=否；用于计算31天内再住院率指标"),
            ("DEATH_FLAG", "varchar(10)", "N", "死亡标识：1=是 0=否；用于死因统计和医疗质量分析"),
            ("DEATH_DATE", "datetime", "N", "死亡日期时间，仅在DEATH_FLAG=1时填写"),
            ("DEATH_CAUSE_CODE", "varchar(20)", "N", "死亡原因ICD-10编码，用于死因统计分析"),
            ("PHYSICIAN_SIGNATURE_TIME", "datetime", "N", "主治医师电子签名时间，反映病历质量及时性"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源系统标识，如HIS-PM/EMR/MDT，便于追溯数据源头"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间，系统自动生成，不可手动修改"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间，用于增量同步判断"),
        ],
    ),
    (
        "住院手术视图CMS_V_OPER_HG",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("RELATION_FIELD", "varchar(64)", "Y", "关联病案首页的单次住院唯一标识，与CMS_V_BALB的RELATION_FIELD对应"),
            ("PATIENT_ID", "varchar(64)", "Y", "患者院内唯一标识，与病案首页关联"),
            ("OPER_NAME", "varchar(500)", "Y", "手术操作名称，采用国家临床版手术操作标准术语，禁止使用简称或自造词"),
            ("OPER_CODE", "varchar(20)", "Y", "手术ICD-9-CM-3编码，10位标准格式，用于DRG分组和手术编码对照"),
            ("OPER_CLASS_CODE", "varchar(10)", "Y", "手术分级代码：1=四级手术 2=三级手术 3=二级手术 4=一级手术 9=其他"),
            ("OPER_TYPE_CODE", "varchar(10)", "Y", "手术类型代码：1=开放性手术 2=腔镜手术 3=介入手术 4=内镜手术 9=其他"),
            ("OPER_ACCESS_CODE", "varchar(10)", "N", "手术入路方式代码，如经口/经鼻/经皮/开胸等"),
            ("OPER_DURATION_HOURS", "number", "Y", "手术时长（小时），精确到小数点后1位，如1.5表示1小时30分钟"),
            ("DATA_TYPE", "varchar(10)", "Y", "手术数据来源类型：1=住院手术 2=门诊手术 3=治疗性操作"),
            ("OPER_DOC_CODE", "varchar(20)", "Y", "术者代码，执行该手术的主要责任医师"),
            ("OPER_DOC_NAME", "varchar(64)", "Y", "术者姓名，须与医师资质库中姓名一致"),
            ("FIRST_ASS_CODE", "varchar(20)", "N", "第一助手代码"),
            ("FIRST_ASS_NAME", "varchar(64)", "N", "第一助手姓名"),
            ("SECOND_ASS_CODE", "varchar(20)", "N", "第二助手代码"),
            ("SECOND_ASS_NAME", "varchar(64)", "N", "第二助手姓名"),
            ("THIRD_ASS_NAME", "varchar(64)", "N", "第三助手姓名（如有）"),
            ("ANESTHESIA_TYPE_CODE", "varchar(10)", "Y", "麻醉方式代码：1=局部麻醉 2=椎管内麻醉 3=全身麻醉 4=复合麻醉 9=其他"),
            ("ANESTHESIA_TYPE", "varchar(50)", "Y", "麻醉方式（中文描述），与ANESTHESIA_TYPE_CODE对应"),
            ("ANESTHESIA_DOC_CODE", "varchar(20)", "N", "麻醉医师代码"),
            ("ANESTHESIA_DOC_NAME", "varchar(64)", "N", "麻醉医师姓名"),
            ("ANESTHESIA_LEVEL_CODE", "varchar(10)", "Y", "ASA麻醉分级代码：I=健康 II=轻度疾病 III=严重疾病 IV=威胁生命 V=濒死"),
            ("ANESTHESIA_LEVEL", "varchar(20)", "Y", "麻醉分级（中文描述），与ANESTHESIA_LEVEL_CODE对应"),
            ("INCISION_CLASS_CODE", "varchar(10)", "Y", "切口等级代码：I=清洁切口 II=清洁-污染切口 III=污染切口 IV=感染切口"),
            ("INCISION_CLASS", "varchar(20)", "Y", "切口等级（中文描述），反映手术切口污染程度，用于感染监测指标计算"),
            ("HEALING_CODE", "varchar(10)", "Y", "切口愈合类别代码：A=甲级愈合 B=乙级愈合 C=丙级愈合"),
            ("HEALING", "varchar(20)", "Y", "切口愈合类别（中文描述），用于术后感染率和切口愈合质量分析"),
            ("HEALING_COMBINED", "varchar(10)", "Y", "切口等级加愈合类别组合，如I甲/II乙"),
            ("ZQSS", "varchar(10)", "Y", "是否择期手术：1=是 0=否；用于计算择期手术比例指标"),
            ("EMERGENT_FLAG", "varchar(10)", "N", "急诊手术标识：1=是 0=否；与ZQSS互为补充"),
            ("NEW_SURGERY_FLAG", "varchar(10)", "N", "新开展手术标识：1=是 0=否；用于新技术新项目监测"),
            ("OPER_SEQ", "varchar(10)", "Y", "手术顺位，同一次住院多次手术时的编号（1/2/3...）"),
            ("OPER_START_TIME", "datetime", "Y", "手术开始时间，精确到分钟，与手术室麻醉记录系统对接"),
            ("OPER_END_TIME", "datetime", "Y", "手术结束时间，精确到分钟"),
            ("ANES_START_TIME", "datetime", "N", "麻醉开始时间，通常早于手术开始时间，用于计算麻醉总时长"),
            ("ANES_END_TIME", "datetime", "N", "麻醉结束时间，通常晚于手术结束时间（含苏醒期）"),
            ("INCISION_START_TIME", "datetime", "N", "切皮时间，精确到秒，用于手术计时关键节点分析"),
            ("INCISION_END_TIME", "datetime", "N", "缝合开始时间"),
            ("BLEEDING_VOLUME", "number", "N", "术中出血量（ml），麻醉记录单中记录，用于手术安全指标"),
            ("TRANSFUSION_VOLUME", "number", "N", "术中输血量（ml），含红细胞、血浆、全血等"),
            ("URINE_VOLUME", "number", "N", "术中尿量（ml）"),
            ("OPER_SITE_CODE", "varchar(50)", "N", "手术部位代码，采用SNOMED CT解剖部位术语"),
            ("OPER_SITE", "varchar(100)", "N", "手术部位中文描述，如右侧乳房外上象限"),
            ("PATH_SPECIMEN_FLAG", "varchar(10)", "N", "是否送病理标本：1=是 0=否"),
            ("PATH_SPECIMEN_TYPE", "varchar(100)", "N", "病理标本类型，如肿块/淋巴结/黏膜等"),
            ("UNEXPECTED_FINDING_FLAG", "varchar(10)", "N", "术中发现意外情况标识：1=是 0=否"),
            ("UNEXPECTED_FINDING_DESC", "varchar(500)", "N", "意外情况描述，如发现转移灶/粘连严重无法分离等"),
            ("TRANSFUSION_INDICATED", "varchar(10)", "N", "输血指征是否符合规范：1=符合 0=不符合"),
            ("ANTIBIOTIC_PROPHYLAXIS", "varchar(10)", "N", "预防性抗菌药物使用情况：1=使用 0=未使用"),
            ("ANTIBIOTIC_NAME", "varchar(100)", "N", "预防用抗菌药物名称"),
            ("ANTIBIOTIC_ADMIN_TIME", "datetime", "N", "预防用药给药时间，应在切皮前30分钟内"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源系统：OR=手术室系统 EMR=电子病历 HIS=HIS"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "会诊数据视图CMS_V_CONSULT",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("RELATION_FIELD", "varchar(64)", "Y", "关联病案首页的单次住院唯一标识"),
            ("PATIENT_ID", "varchar(64)", "Y", "患者院内唯一标识"),
            ("CONSULT_NO", "varchar(64)", "Y", "会诊单号，全院唯一流水号，格式通常为KH加年份加序号（如KH20250001）"),
            ("CONSULT_TYPE", "varchar(20)", "Y", "会诊类型：1=院内会诊 2=院外会诊 3=多学科MDT会诊 4=远程会诊"),
            ("CONSULT_PRIORITY", "varchar(10)", "Y", "会诊紧急程度：1=普通 2=紧急 3=特急"),
            ("APPLY_DEPT_CODE", "varchar(20)", "Y", "申请科室代码，采用国家卫健委标准科室代码"),
            ("APPLY_DEPT_NAME", "varchar(100)", "Y", "申请科室名称"),
            ("TARGET_DEPT_CODE", "varchar(20)", "Y", "被申请科室代码，即受邀提供会诊意见的科室"),
            ("TARGET_DEPT_NAME", "varchar(100)", "Y", "被申请科室名称"),
            ("APPLICANT_CODE", "varchar(20)", "Y", "申请人医师代码，即开具会诊单的经治医师"),
            ("APPLICANT_NAME", "varchar(64)", "Y", "申请人医师姓名"),
            ("CONSULT_REASON", "text", "Y", "会诊理由，详细描述申请会诊的临床依据和需要解决的问题，不超过500字"),
            ("CONSULT_PURPOSE", "varchar(500)", "N", "会诊目的，如协助诊断/制定治疗方案/术后管理建议等"),
            ("CONSULT_STATUS", "varchar(20)", "Y", "会诊状态：0=已申请待接收 1=已接收待执行 2=执行中 3=已完成 4=已取消 5=已超时"),
            ("REQUIRED_TIME", "datetime", "Y", "要求完成时间，根据紧急程度自动计算或手动指定，用于时效性考核"),
            ("ACTUAL_TIME", "datetime", "N", "实际完成时间，即会诊医师签字确认的时间"),
            ("CONSULT_DOC_CODE", "varchar(20)", "N", "会诊医师代码，受邀并提供会诊意见的医师"),
            ("CONSULT_DOC_NAME", "varchar(64)", "N", "会诊医师姓名"),
            ("CONSULT_OPINION", "text", "Y", "会诊意见，包含诊断意见、治疗建议、注意事项等，可富文本格式存储"),
            ("CONSULT_OPINION_TIME", "datetime", "N", "会诊意见填写时间"),
            ("FOLLOW_UP_PLAN", "varchar(500)", "N", "后续随访计划，会诊医师提出的下一步处理建议"),
            ("EXECUTION_RESULT", "varchar(500)", "N", "执行结果，申请科室采纳会诊意见的情况及效果反馈"),
            ("TIME_SPENT_MINUTES", "number", "N", "实际耗时（分钟），从申请到完成的时间差，用于会诊及时率统计"),
            ("REMOTE_FLAG", "varchar(10)", "N", "是否远程会诊：1=是 0=否；远程会审议价和质控规则不同"),
            ("REMOTE_PLATFORM", "varchar(50)", "N", "远程会诊平台名称，如微医/好大夫等"),
            ("PAYMENT_STATUS", "varchar(10)", "N", "会诊费用支付状态：0=未收费 1=已收费 2=已减免"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源系统标识，如EMR/HIS/CONSULT"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "医师资质视图CMS_V_PHYSICIAN",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("PHYSICIAN_CODE", "varchar(20)", "Y", "医师院内唯一编码，与HR系统员工编号一致，全系统通用"),
            ("NAME", "varchar(64)", "Y", "医师真实姓名，须与执业证书一致，支持生僻字Unicode编码"),
            ("PRactitioner_NO", "varchar(64)", "Y", "执业医师证号，国家卫健委统一颁发，16位字母数字组合"),
            ("GENDER_CODE", "varchar(10)", "Y", "性别代码：1=男 2=女"),
            ("BIRTH_DATE", "date", "N", "出生日期，格式YYYY-MM-DD"),
            ("EDUCATION_CODE", "varchar(10)", "Y", "学历代码：1=博士 2=硕士 3=本科 4=大专 5=中专 9=其他"),
            ("EDUCATION_NAME", "varchar(20)", "Y", "学历名称（中文），与EDUCATION_CODE对应"),
            ("TITLE_CODE", "varchar(20)", "Y", "职称代码，参考国家卫健委卫生技术资格考试标准：ZY01=主任医师 ZY02=副主任医师 ZY03=主治医师 ZY04=住院医师"),
            ("TITLE_NAME", "varchar(50)", "Y", "职称名称（中文），如主任医师/副主任医师等"),
            ("TITLE_DATE", "date", "N", "职称聘任日期，影响手术权限分级"),
            ("DEPT_CODE", "varchar(20)", "Y", "所属科室代码，采用国家卫健委标准科室代码"),
            ("DEPT_NAME", "varchar(100)", "Y", "所属科室名称"),
            ("POSITION_CODE", "varchar(10)", "N", "岗位类别代码：1=临床 2=护理 3=医技 4=药学 9=其他"),
            ("POSITION_NAME", "varchar(20)", "N", "岗位类别名称（中文）"),
            ("CREDENTIAL_TYPE", "varchar(20)", "Y", "资质类型：1=执业医师资格 2=执业护士资格 3=药师资格 4=技师资格"),
            ("CREDENTIAL_NAME", "varchar(50)", "Y", "资质名称（中文），如临床执业医师/口腔执业医师等"),
            ("CREDENTIAL_NO", "varchar(64)", "Y", "资质证书编号，与CREDENTIAL_TYPE对应"),
            ("CREDENTIAL_STATUS", "varchar(20)", "Y", "资质状态：1=有效 2=过期 3=暂停 4=注销"),
            ("ISSUE_DATE", "date", "N", "证书签发日期"),
            ("EXPIRY_DATE", "date", "N", "证书到期日期，用于预警管理和自动提醒续证"),
            ("SURGERY_LEVEL_1", "varchar(10)", "N", "四级手术授权标识：1=有授权 0=无授权；与职称和年限挂钩"),
            ("SURGERY_LEVEL_2", "varchar(10)", "N", "三级手术授权标识"),
            ("SURGERY_LEVEL_3", "varchar(10)", "N", "二级手术授权标识"),
            ("SURGERY_LEVEL_4", "varchar(10)", "N", "一级手术授权标识"),
            ("ANTIBIOTIC_LEVEL", "varchar(10)", "N", "抗菌药物处方权限等级：1=限制使用级 2=特殊使用级 0=无权限"),
            ("NARCOTIC_PRESCRIPTION", "varchar(10)", "N", "麻醉药品处方权：1=有 0=无；需单独认证考试"),
            ("IS_CHIEF", "varchar(10)", "N", "是否科室负责人：1=是 0=否，影响管理权限和数据统计"),
            ("PHONE", "varchar(32)", "N", "院内联系电话/分机号"),
            ("EMAIL", "varchar(100)", "N", "工作邮箱，用于系统通知和消息推送"),
            ("STATUS", "varchar(10)", "Y", "在职状态：1=在职 2=休假 3=离职 4=退休"),
            ("HIRE_DATE", "date", "N", "入职日期，用于司龄统计和绩效考核"),
            ("TRAINING_HOURS_YEAR", "number", "N", "本年度继续教育学时数，用于学分管理和资质年审"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源：HR=人力资源系统 EMR=电子病历系统 CREDENTIAL=资质证书系统"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "排班数据视图CMS_V_SCHEDULE",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("RELATION_FIELD", "varchar(64)", "Y", "排班记录唯一标识，与医生排班表主键对应"),
            ("SCHEDULE_DATE", "date", "Y", "排班日期，格式YYYY-MM-DD，每日一条记录，支持节假日标记"),
            ("PHYSICIAN_CODE", "varchar(20)", "Y", "排班医师院内编码，关联CMS_V_PHYSICIAN"),
            ("PHYSICIAN_NAME", "varchar(64)", "Y", "排班医师姓名，冗余字段便于查询，需与医师库保持一致"),
            ("DEPT_CODE", "varchar(20)", "Y", "所属科室代码"),
            ("DEPT_NAME", "varchar(100)", "Y", "所属科室名称"),
            ("SHIFT_TYPE", "varchar(20)", "Y", "班次类型：1=早班(8:00-16:00) 2=午班(16:00-0:00) 3=夜班(0:00-8:00) 4=值班 5=休班 6=病假 7=事假"),
            ("SHIFT_TYPE_NAME", "varchar(20)", "Y", "班次类型中文描述，与SHIFT_TYPE对应"),
            ("SHIFT_START_TIME", "time", "N", "班次开始时间，如08:00:00，夜班跨天按实际时刻记录"),
            ("SHIFT_END_TIME", "time", "N", "班次结束时间，如16:00:00"),
            ("DUTY_AREA_CODE", "varchar(20)", "N", "值班区域代码，如内科病区/外科ICU，仅值班/夜班时填写"),
            ("DUTY_AREA_NAME", "varchar(100)", "N", "值班区域名称"),
            ("SUBSTITUDE_CODE", "varchar(20)", "N", "替班医师代码，当SHIFT_TYPE=替班时填写，关联CMS_V_PHYSICIAN"),
            ("SUBSTITUDE_NAME", "varchar(64)", "N", "替班医师姓名"),
            ("SUBSTITUTE_REASON", "varchar(200)", "N", "替班原因，如病假/年假/进修等"),
            ("ONCALL_FLAG", "varchar(10)", "N", "是否二线值班/备班：1=是 0=否，影响夜间呼叫响应考核"),
            ("CLASS_ROOM_CODE", "varchar(20)", "N", "授课/培训教室代码（教学医院使用）"),
            ("CLASS_ROOM_NAME", "varchar(100)", "N", "授课/培训教室名称"),
            ("CONSULTATION_ROOM_CODE", "varchar(20)", "N", "会诊地点代码（院外会诊时使用）"),
            ("OUTPATIENT_FLAG", "varchar(10)", "N", "是否为门诊排班：1=是 0=否；门诊与病房排班考核指标不同"),
            ("OUTPATIENT_CLINIC_CODE", "varchar(20)", "N", "门诊诊室代码（门诊排班时填写）"),
            ("OUTPATIENT_CLINIC_NAME", "varchar(100)", "N", "门诊诊室名称"),
            ("OPERATION_ROOM_CODE", "varchar(20)", "N", "手术间代码（手术室排班时填写）"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源：SCHED=排班系统 HR=人事系统 EMR=排班模块"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "不良事件视图CMS_V_INCIDENT",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("REPORT_NO", "varchar(64)", "Y", "事件编号，全院唯一，格式BL加年份加月份加序号，如BL202508001"),
            ("REPORT_TYPE", "varchar(50)", "Y", "事件类型，参考国家卫健委不良事件分类标准：1=药物事件 2=输血事件 3=跌倒/坠床 4=压疮 5=导管事件 6=手术事件 7=诊断延误 8=院感事件 9=其他"),
            ("REPORT_SUBTYPE", "varchar(100)", "N", "事件子类型，在REPORT_TYPE基础上进一步细化，如药物事件下分给药错误/过敏事件等"),
            ("REPORT_LEVEL", "varchar(10)", "Y", "事件级别：I=警告事件（死亡/严重残疾） II=不良后果事件 III=未造成后果事件 IV=隐患事件（Near Miss）"),
            ("REPORT_LEVEL_NAME", "varchar(20)", "Y", "事件级别中文描述，与REPORT_LEVEL对应"),
            ("PATIENT_ID", "varchar(64)", "N", "关联患者ID，涉及患者时必填"),
            ("RELATION_FIELD", "varchar(64)", "N", "关联病案首页标识，住院患者必填"),
            ("REPORTER_CODE", "varchar(20)", "Y", "上报人医师/护士代码"),
            ("REPORTER_NAME", "varchar(64)", "Y", "上报人姓名"),
            ("REPORTER_DEPT_CODE", "varchar(20)", "Y", "上报人所属科室代码"),
            ("REPORT_DEPT_NAME", "varchar(100)", "Y", "上报科室名称"),
            ("REPORT_TIME", "datetime", "Y", "上报时间，精确到分钟，用于统计上报及时率"),
            ("OCCURRENCE_TIME", "datetime", "N", "事件发生时间，精确到分钟，用于根因分析"),
            ("OCCURRENCE_LOCATION", "varchar(200)", "N", "事件发生地点，如外科三区3床/放射科CT室"),
            ("REPORT_CONTENT", "text", "Y", "事件描述，包含事件经过、发现过程、初步处理措施，500字以内"),
            ("CONSEQUENCE_DESC", "varchar(500)", "N", "后果描述，事件对患者造成的实际伤害程度"),
            ("STANDARD_PROCESS", "varchar(500)", "N", "标准处理流程对照，描述正常情况下应如何处理此事件"),
            ("STATUS", "varchar(20)", "Y", "处理状态：0=待上报确认 1=已确认待调查 2=调查中 3=待整改 4=已整改 5=已关闭 6=已驳回"),
            ("INVESTIGATOR_CODE", "varchar(20)", "N", "调查人代码，质控科或相关职能科室人员"),
            ("INVESTIGATOR_NAME", "varchar(64)", "N", "调查人姓名"),
            ("INVESTIGATION_RESULT", "text", "N", "调查结论，包含直接原因和根本原因分析，建议500字以内"),
            ("CORRECTIVE_ACTION", "text", "N", "整改措施，具体的改进方案和预期效果"),
            ("COMPLETION_DEADLINE", "date", "N", "整改完成期限，根据事件级别设定不同时限（I级<=3天 II级<=7天）"),
            ("FOLLOW_UP_RESULT", "text", "N", "跟踪验证结果，整改后的效果评估"),
            ("FOLLOW_UP_DATE", "date", "N", "跟踪验证日期"),
            ("ROOT_CAUSE_ANALYSIS", "text", "N", "根因分析（RCA），采用鱼骨图或5Why法分析的结论"),
            ("SIMILAR_INCIDENTS_COUNT", "number", "N", "同类事件历史发生次数，用于趋势分析和风险预警"),
            ("LEARNING_MATERIAL", "varchar(500)", "N", "学习材料链接或标题，将本案转化为培训素材"),
            ("PUBLIC_FLAG", "varchar(10)", "N", "是否公开通报：1=是 0=否；I级事件通常需全院通报"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源：INCIDENT=不良事件系统 EMR=电子病历模块"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "核心制度执行视图CMS_V_CORESYS",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("SYSTEM_CODE", "varchar(20)", "Y", "制度编码，采用国家卫健委《医疗质量安全核心制度要点》标准编码"),
            ("SYSTEM_NAME", "varchar(100)", "Y", "制度名称，如首诊负责制/三级查房制/会诊制度/术前讨论制度/危重患者抢救制度等18项核心制度"),
            ("CATEGORY", "varchar(50)", "Y", "制度类别，如诊疗管理制度/医疗保障制度/质量持续改进制度等，与制度编码层级对应"),
            ("EXEC_DATE", "date", "Y", "执行日期，统计周期内各制度的执行日期，支持按日/周/月聚合"),
            ("EXECUTOR_CODE", "varchar(20)", "Y", "执行医师代码，负责执行该制度的医师"),
            ("EXECUTOR_NAME", "varchar(64)", "Y", "执行医师姓名"),
            ("EXEC_DEPT_CODE", "varchar(20)", "Y", "执行科室代码"),
            ("EXEC_DEPT_NAME", "varchar(100)", "Y", "执行科室名称"),
            ("PATIENT_ID", "varchar(64)", "N", "关联患者ID，适用于需要患者维度的制度（如三级查房、会诊）"),
            ("RELATION_FIELD", "varchar(64)", "N", "关联病案首页标识，住院患者必填"),
            ("COMPLETION_RATE", "number", "Y", "制度执行完成率，百分比格式（0-100），反映该制度在统计周期内的执行达标比例"),
            ("DEFICIENCY_COUNT", "number", "N", "存在问题次数，该制度执行中发现的不符合项数量"),
            ("ISSUES", "text", "N", "存在问题详情，描述具体违规情形和改进建议，如三级查房记录不及时/会诊单填写不完整等"),
            ("REVIEW_CYCLE", "varchar(20)", "Y", "核查周期：1=每日 2=每周 3=每月 4=每季度 5=不定期抽查"),
            ("REVIEWER_CODE", "varchar(20)", "N", "核查人代码，质控科或科室质控员"),
            ("REVIEWER_NAME", "varchar(64)", "N", "核查人姓名"),
            ("REVIEW_DATE", "date", "N", "核查日期，实际进行质量检查的日期"),
            ("REVIEW_METHOD", "varchar(50)", "N", "核查方式：1=系统自动拦截 2=人工抽查 3=专项督查 4=交叉检查"),
            ("SCORE", "number", "N", "考核得分（百分制），根据制度执行符合情况打分，用于绩效挂钩"),
            ("FOLLOW_UP_REQUIRED", "varchar(10)", "N", "是否需要整改跟进：1=是 0=否"),
            ("CORRECTIVE_DEADLINE", "date", "N", "整改截止日期"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源：QC=质控系统 EMR=电子病历 PE=绩效管理"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "MDT会诊视图CMS_V_MDT",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("RELATION_FIELD", "varchar(64)", "Y", "关联病案首页的单次住院唯一标识"),
            ("PATIENT_ID", "varchar(64)", "Y", "患者院内唯一标识"),
            ("MDT_NO", "varchar(64)", "Y", "MDT编号，全院唯一流水号，格式MDT加年份加序号，如MDT20250001"),
            ("TITLE", "varchar(200)", "Y", "MDT讨论标题，简明扼要概括讨论主题，如肺癌伴骨转移多学科诊疗讨论"),
            ("DISEASE_TYPE", "varchar(100)", "Y", "疾病类型，如恶性肿瘤/罕见病/疑难杂症/术后并发症等，用于病种结构分析"),
            ("PRIMARY_DIAG_CODE", "varchar(20)", "N", "主要诊断ICD-10编码"),
            ("PRIMARY_DIAG_NAME", "varchar(200)", "N", "主要诊断名称"),
            ("APPLY_DEPT_CODE", "varchar(20)", "Y", "申请科室代码"),
            ("APPLY_DEPT_NAME", "varchar(100)", "Y", "申请科室名称"),
            ("APPLICANT_CODE", "varchar(20)", "Y", "申请人代码，即发起MDT申请的经治医师"),
            ("APPLICANT_NAME", "varchar(64)", "Y", "申请人姓名"),
            ("APPLY_REASON", "text", "Y", "申请理由，说明为何需要多学科会诊，包括病情复杂程度和决策难点"),
            ("PLANNED_TIME", "datetime", "Y", "计划开始时间，精确到分钟，用于排程和资源协调"),
            ("ACTUAL_TIME", "datetime", "N", "实际开始时间，如延期需填写实际时间用于时效分析"),
            ("END_TIME", "datetime", "N", "结束时间，用于计算MDT讨论总时长"),
            ("LOCATION", "varchar(200)", "Y", "讨论地点，如行政楼3层会议室A/外科示教室等"),
            ("MODERATOR_CODE", "varchar(20)", "N", "主持人代码，通常由高年资主任医师担任"),
            ("MODERATOR_NAME", "varchar(64)", "N", "主持人姓名"),
            ("PARTICIPANT_COUNT", "number", "Y", "参与医师人数，含主持人和所有发言医师，用于工作量统计"),
            ("PARTICIPANT_DEPTS", "varchar(500)", "N", "参与科室列表，逗号分隔，如肿瘤科,胸外科,放疗科,病理科,影像科"),
            ("STATUS", "varchar(20)", "Y", "MDT状态：0=待安排 1=已排程 2=讨论中 3=已完成 4=已取消 5=已延期"),
            ("CONCLUSION", "text", "Y", "MDT结论，包含最终诊断意见和推荐治疗方案，是核心输出内容，不限字数"),
            ("TREATMENT_PLAN", "text", "N", "具体治疗方案，在CONCLUSION基础上细化为可执行的医嘱条目"),
            ("EVIDENCE_LEVEL", "varchar(20)", "N", "循证医学证据等级：A=高级证据 B=中等证据 C=低级别证据 D=专家共识"),
            ("FOLLOW_UP_REQUIRED", "varchar(10)", "N", "是否需要随访：1=是 0=否"),
            ("FOLLOW_UP_PLAN", "varchar(500)", "N", "随访计划，包括随访时间节点和关注指标"),
            ("TRANSCRIPT_URL", "varchar(500)", "N", "讨论记录附件链接，可指向PDF存档或音视频录像"),
            ("PERFORMANCE_CONSULTATION", "varchar(10)", "N", "是否涉及绩效结算：1=是 0=否，影响MDT费用分摊"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源：MDT=MDT系统 EMR=电子病历会诊模块"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "培训考试视图CMS_V_TRAINING",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("EXAM_NO", "varchar(64)", "Y", "考试编号，全院唯一流水号，格式KS加年份加月份加序号，如KS202508001"),
            ("EXAM_TYPE", "varchar(20)", "Y", "考试类型：1=岗前培训考试 2=年度考核 3=专项技能培训 4=职称晋升考试 5=法律法规考试"),
            ("TITLE", "varchar(200)", "Y", "考试标题，完整描述考试名称，如2025年度医师三基考试"),
            ("COURSE_NAME", "varchar(200)", "Y", "课程名称，与培训管理系统中的课程名称一致"),
            ("COURSE_ID", "varchar(64)", "N", "课程ID，关联培训管理系统课程库"),
            ("PARTICIPANT_CODE", "varchar(20)", "Y", "考生医师代码，关联CMS_V_PHYSICIAN"),
            ("PARTICIPANT_NAME", "varchar(64)", "Y", "考生姓名"),
            ("PARTICIPANT_DEPT_CODE", "varchar(20)", "Y", "考生所属科室代码"),
            ("PARTICIPANT_DEPT_NAME", "varchar(100)", "Y", "考生所属科室名称"),
            ("TOTAL_SCORE", "number", "Y", "考试总分，百分制，用于设定合格线"),
            ("PASSING_SCORE", "number", "Y", "合格分数线，不同考试类型有不同的合格标准（如三基考试>=60分）"),
            ("SCORE", "number", "Y", "考生实际得分，百分制，精确到小数点后1位"),
            ("PASSED", "varchar(10)", "Y", "是否通过：1=通过 0=未通过；用于统计合格率指标"),
            ("SUBMITTED_TIME", "datetime", "Y", "提交时间，考生完成试卷并提交的时间戳"),
            ("EXAM_DURATION_MIN", "number", "N", "考试用时（分钟），用于分析答题速度和题型难度"),
            ("QUESTION_COUNT", "number", "N", "试卷总题数"),
            ("CORRECT_COUNT", "number", "N", "答对题数，用于计算正确率"),
            ("ERROR_RATE", "number", "N", "错误率（百分比），用于知识薄弱点分析"),
            ("ATTENDANCE_MODE", "varchar(20)", "N", "参考方式：1=现场考试 2=在线考试 3=混合模式"),
            ("PROCTOR_NAME", "varchar(64)", "N", "监考人员姓名（现场考试）"),
            ("EXAM_ROOM", "varchar(100)", "N", "考场名称（现场考试）"),
            ("RETAKE_COUNT", "number", "N", "补考次数，用于分析考试通过率趋势"),
            ("CERTIFICATE_ISSUED", "varchar(10)", "N", "是否颁发证书：1=是 0=否"),
            ("CERTIFICATE_NO", "varchar(64)", "N", "证书编号（如颁发证书）"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源：TRAINING=培训系统 EXAM=考试系统 EMR=继续教育模块"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
    (
        "质量指标视图CMS_V_METRIC",
        ["字段名", "类型", "是否必填", "字段含义/备注"],
        [
            ("METRIC_CODE", "varchar(30)", "Y", "指标编码，采用国家卫健委《医院质量监测系统(HQMS)指标体系》标准编码，全局唯一"),
            ("METRIC_NAME", "varchar(200)", "Y", "指标名称，完整官方名称，如住院患者手术比例/平均住院日/出院患者住院费用等"),
            ("CATEGORY", "varchar(50)", "Y", "指标类别：1=效率类 2=质量类 3=安全类 4=药事类 5=护理类 6=服务类 7=结构类"),
            ("CATEGORY_NAME", "varchar(50)", "Y", "指标类别中文名，与CATEGORY_CODE对应"),
            ("UNIT", "varchar(20)", "Y", "计量单位：%（百分比）、次（次数）、天（天数）、元（金额）、人（人数）、无（比值/率）"),
            ("DIRECTION", "varchar(20)", "Y", "导向方向：1=越高越好（如治愈率） 2=越低越好（如平均住院日） 3=适中（如合理用药率）"),
            ("CALCULATION_FORMULA", "text", "Y", "计算公式，详细描述分子/分母定义及数据来源，如平均住院日=出院者占用总床日/出院人数"),
            ("DATA_SOURCE_TABLE", "varchar(100)", "N", "数据来源表名，指向具体数据源，如v_balb/v_oper_hg/v_incident"),
            ("COMPUTE_FREQUENCY", "varchar(20)", "N", "计算频次：1=实时 2=每日 3=每月 4=每季度 5=每年"),
            ("BASELINE_VALUE", "number", "N", "基线值，历史同期参考值，用于同比分析"),
            ("TARGET_VALUE", "number", "Y", "目标值，医院年度质量目标或行业标准值，用于达标判定"),
            ("LATEST_VALUE", "number", "Y", "当前值，最近一个统计周期的计算结果"),
            ("PREV_PERIOD_VALUE", "number", "N", "上一周期值，用于环比分析计算增长率"),
            ("YOY_CHANGE_RATE", "number", "N", "同比变化率（百分比），（本期-去年同期）/去年同期*100%"),
            ("MOY_CHANGE_RATE", "number", "N", "环比变化率（百分比），（本期-上期）/上期*100%"),
            ("COMPLIANCE_STATUS", "varchar(20)", "Y", "达标状态：1=达标（绿色） 2=预警（黄色，偏离目标10%-20%） 3=不达标（红色，偏离目标>20%）"),
            ("PERIOD", "varchar(20)", "Y", "统计周期，如2025-08/2025-Q2/2025年度，格式需与周期维度表一致"),
            ("PERIOD_START", "date", "N", "统计周期起始日期"),
            ("PERIOD_END", "date", "N", "统计周期截止日期"),
            ("COMPUTED_BY", "varchar(64)", "N", "计算执行人/系统，如QC系统自动/人工填报"),
            ("COMPUTED_TIME", "datetime", "N", "计算时间"),
            ("TREND_FLAG", "varchar(10)", "N", "趋势标识：1=改善 2=恶化 3=持平，基于最近3个周期趋势判断"),
            ("RANK_AMONG_DEPTS", "number", "N", "在院内科室排名（1=最好），用于科室间横向比较"),
            ("NOTES", "varchar(500)", "N", "备注，异常情况说明，如数据缺失/计算口径变更等"),
            ("DATA_SOURCE_SYSTEM", "varchar(50)", "Y", "数据来源系统标识"),
            ("CREATE_TIME", "datetime", "Y", "记录创建时间"),
            ("UPDATE_TIME", "datetime", "Y", "最后更新时间"),
        ],
    ),
]


def build_workbook():
    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # 删除默认sheet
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
