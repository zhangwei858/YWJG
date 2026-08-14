"""三级公立医院绩效考核种子数据。"""
from __future__ import annotations

import logging
import random

from ..database import db

logger = logging.getLogger(__name__)

PH_ASSESSMENT_INDICATORS = [
    # 医疗质量 (10项, 4项国家监测)
    {"dim": "医疗质量", "code": "D-01", "name": "出院患者手术占比", "unit": "%", "target": "≥30", "dir": "越高越好", "monitor": False, "weight": 1},
    {"dim": "医疗质量", "code": "D-02", "name": "出院患者微创手术占比", "unit": "%", "target": "≥15", "dir": "越高越好", "monitor": False, "weight": 1},
    {"dim": "医疗质量", "code": "D-03", "name": "出院患者三级手术占比", "unit": "%", "target": "≥25", "dir": "越高越好", "monitor": False, "weight": 1},
    {"dim": "医疗质量", "code": "D-04", "name": "出院患者四级手术占比", "unit": "%", "target": "≥10", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "医疗质量", "code": "D-05", "name": "手术患者并发症发生率", "unit": "%", "target": "≤2", "dir": "越低越好", "monitor": False, "weight": 1},
    {"dim": "医疗质量", "code": "D-06", "name": "I类切口手术部位感染率", "unit": "%", "target": "≤0.5", "dir": "越低越好", "monitor": False, "weight": 1},
    {"dim": "医疗质量", "code": "D-07", "name": "DRG-CMI值", "unit": "值", "target": "≥1.0", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "医疗质量", "code": "D-08", "name": "DRG组数", "unit": "组", "target": "≥600", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "医疗质量", "code": "D-09", "name": "低风险组死亡率", "unit": "%", "target": "≤0.1", "dir": "越低越好", "monitor": True, "weight": 2},
    {"dim": "医疗质量", "code": "D-10", "name": "外科手术前关节脱位发生率", "unit": "%", "target": "≤0.5", "dir": "越低越好", "monitor": False, "weight": 1},
    # 运营效率 (9项, 5项国家监测)
    {"dim": "运营效率", "code": "E-01", "name": "门诊收入占比", "unit": "%", "target": "≥35", "dir": "越高越好", "monitor": False, "weight": 1},
    {"dim": "运营效率", "code": "E-02", "name": "门诊收入中来自医保基金比例", "unit": "%", "target": "≥40", "dir": "越高越好", "monitor": False, "weight": 1},
    {"dim": "运营效率", "code": "E-03", "name": "住院收入中来自医保基金比例", "unit": "%", "target": "≥50", "dir": "越高越好", "monitor": False, "weight": 1},
    {"dim": "运营效率", "code": "E-04", "name": "医疗服务收入占医疗收入比例", "unit": "%", "target": "≥35", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "运营效率", "code": "E-05", "name": "人员支出占业务支出比重", "unit": "%", "target": "≥35", "dir": "适中", "monitor": True, "weight": 2},
    {"dim": "运营效率", "code": "E-06", "name": "万元收入耗材支出", "unit": "元", "target": "≤250", "dir": "越低越好", "monitor": True, "weight": 2},
    {"dim": "运营效率", "code": "E-07", "name": "床位使用率", "unit": "%", "target": "93", "dir": "适中", "monitor": True, "weight": 2},
    {"dim": "运营效率", "code": "E-08", "name": "出院患者平均住院日", "unit": "天", "target": "≤9", "dir": "越低越好", "monitor": False, "weight": 1},
    {"dim": "运营效率", "code": "E-09", "name": "每名执业医师日均担负诊疗人次", "unit": "人次", "target": "≤10", "dir": "适中", "monitor": False, "weight": 1},
    # 持续发展 (8项, 4项国家监测)
    {"dim": "持续发展", "code": "F-01", "name": "专科能力（CMI）", "unit": "值", "target": "≥1.0", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "持续发展", "code": "F-02", "name": "手术患者术后住院期间死亡率", "unit": "%", "target": "≤0.5", "dir": "越低越好", "monitor": False, "weight": 1},
    {"dim": "持续发展", "code": "F-03", "name": "住院医师首次医师资格考试通过率", "unit": "%", "target": "≥80", "dir": "越高越好", "monitor": False, "weight": 1},
    {"dim": "持续发展", "code": "F-04", "name": "医院承担培养医学人才工作成效", "unit": "分", "target": "≥80", "dir": "越高越好", "monitor": False, "weight": 1},
    {"dim": "持续发展", "code": "F-05", "name": "每百名卫生技术人员科研项目经费", "unit": "万元", "target": "≥100", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "持续发展", "code": "F-06", "name": "每百名卫生技术人员科研成果转化金额", "unit": "万元", "target": "≥10", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "持续发展", "code": "F-07", "name": "公共财政支出占总支出比例", "unit": "%", "target": "≥15", "dir": "越高越好", "monitor": False, "weight": 1},
    {"dim": "持续发展", "code": "F-08", "name": "医务人员中高级职称占比", "unit": "%", "target": "≥40", "dir": "越高越好", "monitor": False, "weight": 1},
    # 满意度评价 (3项, 3项国家监测)
    {"dim": "满意度评价", "code": "G-01", "name": "门诊患者满意度", "unit": "%", "target": "≥90", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "满意度评价", "code": "G-02", "name": "住院患者满意度", "unit": "%", "target": "≥92", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "满意度评价", "code": "G-03", "name": "医务人员满意度", "unit": "%", "target": "≥85", "dir": "越高越好", "monitor": True, "weight": 2},
    # 国家监测附加指标
    {"dim": "国家监测", "code": "N-01", "name": "合理用药（抗菌药物使用强度DDDs）", "unit": "DDDs", "target": "≤40", "dir": "越低越好", "monitor": True, "weight": 2},
    {"dim": "国家监测", "code": "N-02", "name": "电子病历应用功能水平分级", "unit": "级", "target": "≥4", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "国家监测", "code": "N-03", "name": "重点监控高值医用耗材收入占比", "unit": "%", "target": "≤10", "dir": "越低越好", "monitor": True, "weight": 2},
    {"dim": "国家监测", "code": "N-04", "name": "重点专业质量控制指标覆盖率", "unit": "%", "target": "≥90", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "国家监测", "code": "N-05", "name": "单病种质量控制指标覆盖率", "unit": "%", "target": "≥80", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "国家监测", "code": "N-06", "name": "大型医用设备检查阳性率", "unit": "%", "target": "≥70", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "国家监测", "code": "N-07", "name": "优质护理服务病房覆盖率", "unit": "%", "target": "100", "dir": "越高越好", "monitor": True, "weight": 2},
    {"dim": "国家监测", "code": "N-08", "name": "日间手术占择期手术比例", "unit": "%", "target": "≥10", "dir": "越高越好", "monitor": True, "weight": 2},
]


async def seed_ph_assessment() -> int:
    """初始化 ph_assessment_indicators 和 ph_assessment_scores 种子数据。"""
    # 检查是否已有数据
    count = await db.fetchval("SELECT COUNT(*) FROM ph_assessment_indicators")
    if count and int(count) > 0:
        logger.info("[seed] ph_assessment 数据已存在，跳过")
        return 0

    # 插入指标
    insert_ind = """
        INSERT INTO ph_assessment_indicators
            (dimension, indicator_code, indicator_name, unit, target_value, direction, is_national_monitor, weight, sort_order)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        RETURNING id
    """
    inserted_ids: list[int] = []
    for idx, ind in enumerate(PH_ASSESSMENT_INDICATORS):
        row = await db.fetchrow(
            insert_ind,
            ind["dim"], ind["code"], ind["name"], ind["unit"],
            ind["target"], ind["dir"],
            1 if ind["monitor"] else 0,
            ind["weight"],
            idx,
        )
        if row:
            inserted_ids.append(int(row["id"]))

    # 插入成绩（模拟三甲医院水平，baseLevel 0.82）
    insert_score = """
        INSERT INTO ph_assessment_scores
            (indicator_id, current_value, score, max_score, national_avg, province_avg,
             rank_national, rank_province, trend, status, eval_period, data_source, remark)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
    """
    trends = ["上升", "上升", "持平", "下降"]
    statuses = ["优秀", "达标", "待改进", "不达标"]
    data_sources = ["国家卫健委直报系统", "省卫健委质控平台", "HIS系统提取", "DRG分组器", "病案首页系统"]
    remarks = ["指标持续改善", "排名稳步提升", "需关注趋势变化", "已达目标值", "接近全国平均水平", "高于省级平均"]

    seeded = 0
    for ind_id in inserted_ids:
        # 基础得分 60-95 之间随机
        base_score = round(60 + random.random() * 35, 1)
        score = round(base_score, 1)
        max_score = 100.0

        # 当前值
        current_value = round(base_score * (0.85 + random.random() * 0.2), 1)

        # 排名
        rank_national = random.randint(100, 2000)
        rank_province = random.randint(1, 100)

        #  national/province 均值
        national_avg = round(current_value * (0.85 + random.random() * 0.15), 1)
        province_avg = round(current_value * (0.88 + random.random() * 0.1), 1)

        trend = trends[random.randint(0, len(trends) - 1)]
        status = random.choices(statuses, weights=[0.15, 0.55, 0.22, 0.08])[0]

        await db.execute(
            insert_score,
            ind_id, current_value, score, max_score,
            national_avg, province_avg,
            rank_national, rank_province,
            trend, status,
            "2026年上半年",
            data_sources[random.randint(0, len(data_sources) - 1)],
            remarks[random.randint(0, len(remarks) - 1)],
        )
        seeded += 1

    logger.info(f"[seed] ph_assessment 写入完成: {len(inserted_ids)} 条指标, {seeded} 条成绩")
    return seeded
