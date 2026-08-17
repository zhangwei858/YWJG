// 三级医院评审标准（2025年版）云南省实施细则 — 评审指标种子数据

export interface AccredChapter {
  part: number;
  chapterNumber: string;
  chapterName: string;
  description: string;
  sections: AccredSection[];
}

export interface AccredSection {
  sectionNumber: string;
  sectionName: string;
  description: string;
  indicators: AccredIndicator[];
}

export interface AccredIndicator {
  code: string;
  name: string;
  category: string;
  requirement: string;
  targetValue: string;
  unit: string;
  isKey: boolean;
}

export const accreditationData: AccredChapter[] = [
  // ==================== 第一部分：前置要求 ====================
  {
    part: 1,
    chapterNumber: '一',
    chapterName: '前置要求',
    description: '前置要求是医院参加等级评审必须达到的基本条件，不设评分，不符合任意一条即终止评审。',
    sections: [
      {
        sectionNumber: '（一）',
        sectionName: '床位规模',
        description: '申请三级医院评审的，实际开放床位数须达到相应标准',
        indicators: [
          { code: '1.1.1', name: '三级综合医院实际开放床位数', category: '床位规模', requirement: '实际开放床位数≥500张', targetValue: '≥500', unit: '张', isKey: true },
          { code: '1.1.2', name: '三级中医医院实际开放床位数', category: '床位规模', requirement: '实际开放床位数≥400张', targetValue: '≥400', unit: '张', isKey: true },
          { code: '1.1.3', name: '三级专科医院实际开放床位数', category: '床位规模', requirement: '专科医院实际开放床位数≥300张', targetValue: '≥300', unit: '张', isKey: false },
          { code: '1.1.4', name: '床位使用率', category: '床位规模', requirement: '评审前一年床位使用率≥85%', targetValue: '≥85', unit: '%', isKey: true },
        ],
      },
      {
        sectionNumber: '（二）',
        sectionName: '依法执业',
        description: '医院须依法取得执业许可证，诊疗活动符合核准登记范围',
        indicators: [
          { code: '1.2.1', name: '医疗机构执业许可证', category: '依法执业', requirement: '持有有效《医疗机构执业许可证》，按期校验', targetValue: '有效', unit: '', isKey: true },
          { code: '1.2.2', name: '诊疗科目与实际开展一致', category: '依法执业', requirement: '实际开展的诊疗科目与许可证核准登记一致', targetValue: '一致', unit: '', isKey: true },
          { code: '1.2.3', name: '医务人员执业资质', category: '依法执业', requirement: '所有医务人员具备相应执业资质，注册在本院', targetValue: '100%', unit: '', isKey: true },
          { code: '1.2.4', name: '无超范围执业', category: '依法执业', requirement: '无非核准登记诊疗科目开展诊疗活动', targetValue: '无', unit: '', isKey: true },
          { code: '1.2.5', name: '无违规开展技术', category: '依法执业', requirement: '无非准入限制类技术违规开展', targetValue: '无', unit: '', isKey: false },
          { code: '1.2.6', name: '无非法采供血', category: '依法执业', requirement: '无非法采供血行为', targetValue: '无', unit: '', isKey: true },
          { code: '1.2.7', name: '母婴保健技术服务许可', category: '依法执业', requirement: '开展母婴保健技术服务的须取得相应许可', targetValue: '有效', unit: '', isKey: false },
        ],
      },
      {
        sectionNumber: '（三）',
        sectionName: '公益性责任',
        description: '医院须履行公益性责任，承担政府指令性任务',
        indicators: [
          { code: '1.3.1', name: '完成政府指令性任务', category: '公益性责任', requirement: '完成卫生行政部门下达的指令性任务', targetValue: '完成', unit: '', isKey: true },
          { code: '1.3.2', name: '承担突发公共卫生事件救治', category: '公益性责任', requirement: '承担突发公共卫生事件医疗救治任务', targetValue: '完成', unit: '', isKey: true },
          { code: '1.3.3', name: '对口支援基层医疗机构', category: '公益性责任', requirement: '开展对口支援工作，派驻医师下沉基层', targetValue: '≥6人', unit: '人', isKey: false },
          { code: '1.3.4', name: '开展健康教育和健康促进', category: '公益性责任', requirement: '开展健康教育、健康促进活动，年≥12次', targetValue: '≥12', unit: '次/年', isKey: false },
          { code: '1.3.5', name: '预约诊疗服务', category: '公益性责任', requirement: '开展预约诊疗服务，预约率≥50%', targetValue: '≥50', unit: '%', isKey: false },
          { code: '1.3.6', name: '双向转诊制度', category: '公益性责任', requirement: '建立并实施双向转诊制度', targetValue: '落实', unit: '', isKey: false },
          { code: '1.3.7', name: '日间医疗服务', category: '公益性责任', requirement: '开展日间手术、日间化疗等日间医疗服务', targetValue: '开展', unit: '', isKey: false },
          { code: '1.3.8', name: '医联体建设', category: '公益性责任', requirement: '参与或牵头建设医联体/医共体', targetValue: '参与', unit: '', isKey: false },
        ],
      },
      {
        sectionNumber: '（四）',
        sectionName: '安全管理',
        description: '医院须满足安全管理基本要求',
        indicators: [
          { code: '1.4.1', name: '消防安全', category: '安全管理', requirement: '通过消防验收或备案，消防设施完好有效', targetValue: '合格', unit: '', isKey: true },
          { code: '1.4.2', name: '放射诊疗安全', category: '安全管理', requirement: '放射诊疗建设项目通过预评价和控制效果评价', targetValue: '合格', unit: '', isKey: true },
          { code: '1.4.3', name: '实验室生物安全', category: '安全管理', requirement: '实验室生物安全达到BSL-2级以上', targetValue: 'BSL-2', unit: '', isKey: false },
          { code: '1.4.4', name: '医疗废物管理', category: '安全管理', requirement: '医疗废物分类收集、暂存、转运符合规范', targetValue: '合规', unit: '', isKey: true },
          { code: '1.4.5', name: '危险化学品管理', category: '安全管理', requirement: '危险化学品储存、使用管理规范', targetValue: '合规', unit: '', isKey: false },
          { code: '1.4.6', name: '信息安全管理', category: '安全管理', requirement: '建立信息安全管理制度，通过信息安全等级保护测评', targetValue: '三级', unit: '', isKey: true },
        ],
      },
    ],
  },
  // ==================== 第二部分：医疗服务能力与质量安全监测指标 ====================
  {
    part: 2,
    chapterNumber: '二',
    chapterName: '医疗服务能力与质量安全监测指标',
    description: '由资源配置与运行数据指标、医疗服务能力与医院质量安全指标、重点专业质量控制指标、单病种（术种）质量控制指标四章组成。',
    sections: [
      // -------- 第一章：资源配置与运行数据指标 --------
      {
        sectionNumber: '2.1.1',
        sectionName: '床位配置',
        description: '反映医院床位资源配置情况',
        indicators: [
          { code: '2.1.1.1', name: '实际开放床位数', category: '资源配置', requirement: '与医院规模相适应', targetValue: '≥500', unit: '张', isKey: false },
          { code: '2.1.1.2', name: '床位使用率', category: '资源配置', requirement: '反映床位利用效率', targetValue: '85-95', unit: '%', isKey: true },
          { code: '2.1.1.3', name: '平均住院日', category: '资源配置', requirement: '反映住院效率', targetValue: '≤9', unit: '天', isKey: true },
          { code: '2.1.1.4', name: '床位周转次数', category: '资源配置', requirement: '反映床位周转效率', targetValue: '≥32', unit: '次/年', isKey: false },
        ],
      },
      {
        sectionNumber: '2.1.2',
        sectionName: '卫生技术人员配置',
        description: '反映医院人员配置情况',
        indicators: [
          { code: '2.1.2.1', name: '卫生技术人员数', category: '人员配置', requirement: '与床位规模匹配', targetValue: '≥1.5', unit: '人/床', isKey: false },
          { code: '2.1.2.2', name: '医护比', category: '人员配置', requirement: '医师与护士比例合理', targetValue: '1:2', unit: '', isKey: true },
          { code: '2.1.2.3', name: '床护比', category: '人员配置', requirement: '床位与护士比例', targetValue: '≥1:0.4', unit: '', isKey: true },
          { code: '2.1.2.4', name: '重症医学科床护比', category: '人员配置', requirement: 'ICU床位与护士比例', targetValue: '≥1:2.5', unit: '', isKey: false },
          { code: '2.1.2.5', name: '高级职称医师占比', category: '人员配置', requirement: '副高及以上职称占比', targetValue: '≥25', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.1.3',
        sectionName: '科室配置',
        description: '反映医院科室设置情况',
        indicators: [
          { code: '2.1.3.1', name: '临床科室设置', category: '科室配置', requirement: '内科、外科、妇产科、儿科等主要科室齐全', targetValue: '齐全', unit: '', isKey: true },
          { code: '2.1.3.2', name: '医技科室设置', category: '科室配置', requirement: '检验、放射、药剂、病理等科室齐全', targetValue: '齐全', unit: '', isKey: true },
          { code: '2.1.3.3', name: '重症医学科', category: '科室配置', requirement: '设置独立重症医学科', targetValue: '独立', unit: '', isKey: true },
          { code: '2.1.3.4', name: '急诊科', category: '科室配置', requirement: '设置独立急诊科，24小时应诊', targetValue: '独立', unit: '', isKey: true },
        ],
      },
      {
        sectionNumber: '2.1.4',
        sectionName: '运行数据',
        description: '反映医院运行情况',
        indicators: [
          { code: '2.1.4.1', name: '年门急诊人次', category: '运行数据', requirement: '反映门诊服务量', targetValue: '≥80万', unit: '人次/年', isKey: false },
          { code: '2.1.4.2', name: '年出院人次', category: '运行数据', requirement: '反映住院服务量', targetValue: '≥3万', unit: '人次/年', isKey: false },
          { code: '2.1.4.3', name: '年住院手术台次', category: '运行数据', requirement: '反映手术服务量', targetValue: '≥1万', unit: '台/年', isKey: false },
          { code: '2.1.4.4', name: '门诊次均费用', category: '运行数据', requirement: '门诊次均费用控制', targetValue: '≤300', unit: '元', isKey: true },
          { code: '2.1.4.5', name: '住院次均费用', category: '运行数据', requirement: '住院次均费用控制', targetValue: '≤10000', unit: '元', isKey: true },
        ],
      },
      {
        sectionNumber: '2.1.5',
        sectionName: '科研与教学',
        description: '反映医院科研教学能力',
        indicators: [
          { code: '2.1.5.1', name: '科研项目数', category: '科研教学', requirement: '年度立项科研项目', targetValue: '≥10', unit: '项', isKey: false },
          { code: '2.1.5.2', name: 'SCI论文数', category: '科研教学', requirement: '年度发表SCI论文', targetValue: '≥20', unit: '篇', isKey: false },
          { code: '2.1.5.3', name: '住院医师规范化培训', category: '科研教学', requirement: '承担住院医师规范化培训任务', targetValue: '承担', unit: '', isKey: true },
          { code: '2.1.5.4', name: '继续医学教育', category: '科研教学', requirement: '开展继续医学教育项目', targetValue: '≥15', unit: '项/年', isKey: false },
        ],
      },
      {
        sectionNumber: '2.1.6',
        sectionName: '信息化建设',
        description: '反映医院信息化水平',
        indicators: [
          { code: '2.1.6.1', name: '电子病历应用水平', category: '信息化', requirement: '电子病历系统应用水平分级', targetValue: '≥4级', unit: '', isKey: true },
          { code: '2.1.6.2', name: '医院信息互联互通', category: '信息化', requirement: '互联互通标准化成熟度', targetValue: '≥4级', unit: '', isKey: true },
          { code: '2.1.6.3', name: '智慧服务分级', category: '信息化', requirement: '医院智慧服务分级评估', targetValue: '≥3级', unit: '', isKey: false },
          { code: '2.1.6.4', name: '信息安全等级保护', category: '信息化', requirement: '信息安全等级保护测评', targetValue: '≥三级', unit: '', isKey: true },
        ],
      },
      // -------- 第二章：医疗服务能力与医院质量安全指标 --------
      {
        sectionNumber: '2.2.1',
        sectionName: '医疗质量安全核心制度',
        description: '18项医疗质量安全核心制度落实情况',
        indicators: [
          { code: '2.2.1.1', name: '首诊负责制度执行率', category: '核心制度', requirement: '首诊医师负责制落实', targetValue: '100', unit: '%', isKey: true },
          { code: '2.2.1.2', name: '三级查房制度执行率', category: '核心制度', requirement: '三级医师查房制度落实', targetValue: '≥95', unit: '%', isKey: true },
          { code: '2.2.1.3', name: '会诊制度执行率', category: '核心制度', requirement: '急会诊10分钟到位率', targetValue: '≥95', unit: '%', isKey: true },
          { code: '2.2.1.4', name: '手术安全核查执行率', category: '核心制度', requirement: '手术三方核查执行率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.2.1.5', name: '危急值报告及时率', category: '核心制度', requirement: '危急值报告处理及时率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.2.1.6', name: '抗菌药物分级管理执行率', category: '核心制度', requirement: '特殊使用级抗菌药物审批率', targetValue: '100', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.2.2',
        sectionName: '患者安全目标',
        description: '患者安全管理关键指标',
        indicators: [
          { code: '2.2.2.1', name: '患者身份识别正确率', category: '患者安全', requirement: '两种以上身份识别执行率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.2.2.2', name: '用药安全', category: '患者安全', requirement: '高警示药品管理规范率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.2.2.3', name: '院内跌倒发生率', category: '患者安全', requirement: '住院患者跌倒发生率', targetValue: '≤0.5', unit: '‰', isKey: false },
          { code: '2.2.2.4', name: '院内压疮发生率', category: '患者安全', requirement: '院内压疮发生率', targetValue: '≤0.5', unit: '%', isKey: false },
          { code: '2.2.2.5', name: '非计划重返手术室率', category: '患者安全', requirement: '非计划重返手术室发生率', targetValue: '≤1.5', unit: '‰', isKey: true },
          { code: '2.2.2.6', name: '医院感染发生率', category: '患者安全', requirement: '医院感染发病率', targetValue: '≤5', unit: '%', isKey: true },
        ],
      },
      {
        sectionNumber: '2.2.3',
        sectionName: '医疗质量指标',
        description: '医疗质量核心指标',
        indicators: [
          { code: '2.2.3.1', name: '病历甲级率', category: '医疗质量', requirement: '甲级病历占比', targetValue: '≥90', unit: '%', isKey: true },
          { code: '2.2.3.2', name: '出入院诊断符合率', category: '医疗质量', requirement: '出入院诊断符合率', targetValue: '≥95', unit: '%', isKey: false },
          { code: '2.2.3.3', name: '手术前后诊断符合率', category: '医疗质量', requirement: '手术前后诊断符合率', targetValue: '≥95', unit: '%', isKey: false },
          { code: '2.2.3.4', name: '临床路径入径率', category: '医疗质量', requirement: '临床路径入径率', targetValue: '≥50', unit: '%', isKey: false },
          { code: '2.2.3.5', name: '31天非计划再入院率', category: '医疗质量', requirement: '31天非计划再入院率', targetValue: '≤2.5', unit: '%', isKey: true },
          { code: '2.2.3.6', name: '住院死亡率', category: '医疗质量', requirement: '住院患者死亡率', targetValue: '≤0.8', unit: '%', isKey: true },
        ],
      },
      {
        sectionNumber: '2.2.4',
        sectionName: '合理用药指标',
        description: '药事管理与合理用药',
        indicators: [
          { code: '2.2.4.1', name: '抗菌药物使用强度', category: '合理用药', requirement: 'DDDs/100床日', targetValue: '≤40', unit: 'DDDs', isKey: true },
          { code: '2.2.4.2', name: 'I类切口预防用药率', category: '合理用药', requirement: 'I类切口预防使用抗菌药物率', targetValue: '≤30', unit: '%', isKey: true },
          { code: '2.2.4.3', name: '药占比', category: '合理用药', requirement: '药品收入占医疗收入比', targetValue: '≤30', unit: '%', isKey: false },
          { code: '2.2.4.4', name: '基本药物使用率', category: '合理用药', requirement: '基本药物使用金额占比', targetValue: '≥25', unit: '%', isKey: false },
          { code: '2.2.4.5', name: '静脉用药调配中心', category: '合理用药', requirement: '建立静脉用药调配中心(PHARMACY)', targetValue: '建立', unit: '', isKey: false },
        ],
      },
      {
        sectionNumber: '2.2.5',
        sectionName: '护理质量指标',
        description: '护理质量管理核心指标',
        indicators: [
          { code: '2.2.5.1', name: '优质护理服务覆盖率', category: '护理质量', requirement: '优质护理服务病房覆盖率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.2.5.2', name: '护士离职率', category: '护理质量', requirement: '年度护士离职率', targetValue: '≤5', unit: '%', isKey: false },
          { code: '2.2.5.3', name: '患者身份识别规范率', category: '护理质量', requirement: '护理操作身份识别规范率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.2.5.4', name: '导管非计划拔管率', category: '护理质量', requirement: '非计划拔管发生率', targetValue: '≤1', unit: '‰', isKey: false },
        ],
      },
      // -------- 第三章：重点专业质量控制指标 --------
      {
        sectionNumber: '2.3.1',
        sectionName: '临床用血质量控制指标',
        description: '临床用血安全管理与质量指标',
        indicators: [
          { code: '2.3.1.1', name: '成分输血率', category: '临床用血', requirement: '成分输血占总输血比例', targetValue: '≥95', unit: '%', isKey: true },
          { code: '2.3.1.2', name: '输血前检测率', category: '临床用血', requirement: '输血前传染病检测率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.3.1.3', name: '输血不良反应报告率', category: '临床用血', requirement: '输血不良反应报告率', targetValue: '100', unit: '%', isKey: false },
          { code: '2.3.1.4', name: '每千单位用血输血反应率', category: '临床用血', requirement: '输血反应发生率', targetValue: '≤0.5', unit: '‰', isKey: false },
        ],
      },
      {
        sectionNumber: '2.3.2',
        sectionName: '呼吸内科质量控制指标',
        description: '呼吸内科专业质量控制',
        indicators: [
          { code: '2.3.2.1', name: '慢阻肺急性加重规范治疗率', category: '呼吸内科', requirement: 'AECOPD规范治疗率', targetValue: '≥90', unit: '%', isKey: true },
          { code: '2.3.2.2', name: '哮喘规范治疗率', category: '呼吸内科', requirement: '支气管哮喘规范治疗率', targetValue: '≥90', unit: '%', isKey: false },
          { code: '2.3.2.3', name: '无创通气使用率', category: '呼吸内科', requirement: '无创机械通气使用率', targetValue: '≥30', unit: '%', isKey: false },
          { code: '2.3.2.4', name: '肺功能检查率', category: '呼吸内科', requirement: '住院患者肺功能检查率', targetValue: '≥60', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.3.3',
        sectionName: '产科质量控制指标',
        description: '产科专业质量控制',
        indicators: [
          { code: '2.3.3.1', name: '剖宫产率', category: '产科', requirement: '剖宫产率控制', targetValue: '≤35', unit: '%', isKey: true },
          { code: '2.3.3.2', name: '产后出血发生率', category: '产科', requirement: '产后出血发生率', targetValue: '≤3', unit: '%', isKey: true },
          { code: '2.3.3.3', name: '产前检查覆盖率', category: '产科', requirement: '产前检查覆盖率', targetValue: '≥95', unit: '%', isKey: false },
          { code: '2.3.3.4', name: '新生儿窒息发生率', category: '产科', requirement: '新生儿窒息发生率', targetValue: '≤2', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.3.4',
        sectionName: '护理专业质量控制指标',
        description: '护理专业质量控制',
        indicators: [
          { code: '2.3.4.1', name: '跌倒发生率', category: '护理专业', requirement: '住院患者跌倒发生率', targetValue: '≤0.5', unit: '‰', isKey: true },
          { code: '2.3.4.2', name: '压疮发生率', category: '护理专业', requirement: '院内压疮发生率', targetValue: '≤0.5', unit: '%', isKey: true },
          { code: '2.3.4.3', name: '静脉血栓栓塞症预防率', category: '护理专业', requirement: 'VTE预防措施落实率', targetValue: '≥90', unit: '%', isKey: false },
          { code: '2.3.4.4', name: '给药差错发生率', category: '护理专业', requirement: '护理给药差错发生率', targetValue: '≤0.5', unit: '‰', isKey: true },
        ],
      },
      {
        sectionNumber: '2.3.5',
        sectionName: '心血管内科质量控制指标',
        description: '心血管内科专业质量控制',
        indicators: [
          { code: '2.3.5.1', name: 'STEMI患者D2B时间', category: '心血管内科', requirement: '门到球囊扩张时间', targetValue: '≤90', unit: '分钟', isKey: true },
          { code: '2.3.5.2', name: '急性心梗住院死亡率', category: '心血管内科', requirement: '急性心肌梗死住院死亡率', targetValue: '≤8', unit: '%', isKey: true },
          { code: '2.3.5.3', name: 'PCI术后并发症率', category: '心血管内科', requirement: '经皮冠状动脉介入术后并发症率', targetValue: '≤3', unit: '%', isKey: false },
          { code: '2.3.5.4', name: '心力衰竭规范化治疗率', category: '心血管内科', requirement: '心衰规范化治疗率', targetValue: '≥90', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.3.6',
        sectionName: '麻醉专业质量控制指标',
        description: '麻醉专业质量控制',
        indicators: [
          { code: '2.3.6.1', name: '麻醉非计划拔管率', category: '麻醉专业', requirement: '麻醉期间非计划拔管率', targetValue: '≤1', unit: '‰', isKey: true },
          { code: '2.3.6.2', name: '麻醉意外发生率', category: '麻醉专业', requirement: '麻醉相关意外发生率', targetValue: '≤0.5', unit: '‰', isKey: true },
          { code: '2.3.6.3', name: '术后镇痛满意率', category: '麻醉专业', requirement: '术后镇痛满意度', targetValue: '≥85', unit: '%', isKey: false },
          { code: '2.3.6.4', name: '麻醉术前评估率', category: '麻醉专业', requirement: '麻醉术前评估完成率', targetValue: '100', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.3.7',
        sectionName: '医院感染质量控制指标',
        description: '医院感染管理质量控制',
        indicators: [
          { code: '2.3.7.1', name: '医院感染发病率', category: '医院感染', requirement: '医院感染发病率', targetValue: '≤5', unit: '%', isKey: true },
          { code: '2.3.7.2', name: 'I类切口感染率', category: '医院感染', requirement: 'I类切口手术部位感染率', targetValue: '≤1.5', unit: '%', isKey: true },
          { code: '2.3.7.3', name: '多重耐药菌检出率', category: '医院感染', requirement: '多重耐药菌检出率', targetValue: '≤15', unit: '%', isKey: false },
          { code: '2.3.7.4', name: '手卫生依从率', category: '医院感染', requirement: '医务人员手卫生依从率', targetValue: '≥90', unit: '%', isKey: true },
          { code: '2.3.7.5', name: '抗菌药物治疗前病原学送检率', category: '医院感染', requirement: '使用抗菌药物前病原学送检率', targetValue: '≥50', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.3.8',
        sectionName: '急诊专业质量控制指标',
        description: '急诊专业质量控制',
        indicators: [
          { code: '2.3.8.1', name: '急诊抢救成功率', category: '急诊专业', requirement: '急诊抢救成功率', targetValue: '≥85', unit: '%', isKey: true },
          { code: '2.3.8.2', name: '急会诊响应时间', category: '急诊专业', requirement: '急会诊10分钟到达率', targetValue: '≥95', unit: '%', isKey: true },
          { code: '2.3.8.3', name: '急诊滞留时间', category: '急诊专业', requirement: '急诊滞留时间', targetValue: '≤6', unit: '小时', isKey: false },
          { code: '2.3.8.4', name: '心脏骤停复苏成功率', category: '急诊专业', requirement: '院内心脏骤停复苏成功率', targetValue: '≥20', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.3.9',
        sectionName: '病理专业质量控制指标',
        description: '病理专业质量控制',
        indicators: [
          { code: '2.3.9.1', name: '术中冰冻切片诊断符合率', category: '病理专业', requirement: '术中冰冻与常规诊断符合率', targetValue: '≥95', unit: '%', isKey: true },
          { code: '2.3.9.2', name: '病理报告及时率', category: '病理专业', requirement: '常规病理报告及时率', targetValue: '≥95', unit: '%', isKey: false },
          { code: '2.3.9.3', name: '免疫组化染色合格率', category: '病理专业', requirement: '免疫组化染色合格率', targetValue: '≥98', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.3.10',
        sectionName: '检验专业质量控制指标',
        description: '检验专业质量控制',
        indicators: [
          { code: '2.3.10.1', name: '室内质控开展率', category: '检验专业', requirement: '室内质控项目开展率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.3.10.2', name: '室间质评合格率', category: '检验专业', requirement: '室间质评合格率', targetValue: '≥95', unit: '%', isKey: true },
          { code: '2.3.10.3', name: '危急值报告及时率', category: '检验专业', requirement: '危急值报告及时率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.3.10.4', name: '检验报告及时率', category: '检验专业', requirement: '常规检验报告及时率', targetValue: '≥95', unit: '%', isKey: false },
        ],
      },
      // -------- 第四章：单病种（术种）质量控制指标 --------
      {
        sectionNumber: '2.4.1',
        sectionName: '急性心肌梗死',
        description: '急性心肌梗死单病种质量控制',
        indicators: [
          { code: '2.4.1.1', name: '到达医院后使用阿司匹林率', category: '单病种', requirement: '到达医院后30分钟内使用阿司匹林', targetValue: '≥90', unit: '%', isKey: true },
          { code: '2.4.1.2', name: '再灌注治疗率', category: '单病种', requirement: 'STEMI患者再灌注治疗率', targetValue: '≥90', unit: '%', isKey: true },
          { code: '2.4.1.3', name: '住院死亡率', category: '单病种', requirement: '急性心梗住院死亡率', targetValue: '≤8', unit: '%', isKey: true },
          { code: '2.4.1.4', name: '出院处方他汀率', category: '单病种', requirement: '出院处方他汀类药物率', targetValue: '≥95', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.4.2',
        sectionName: '心力衰竭',
        description: '心力衰竭单病种质量控制',
        indicators: [
          { code: '2.4.2.1', name: '左室功能评价率', category: '单病种', requirement: '住院期间左室功能评价率', targetValue: '≥95', unit: '%', isKey: true },
          { code: '2.4.2.2', name: 'ACEI/ARB使用率', category: '单病种', requirement: '出院处方ACEI/ARB率', targetValue: '≥85', unit: '%', isKey: false },
          { code: '2.4.2.3', name: 'β受体阻滞剂使用率', category: '单病种', requirement: '出院处方β受体阻滞剂率', targetValue: '≥85', unit: '%', isKey: false },
          { code: '2.4.2.4', name: '住院死亡率', category: '单病种', requirement: '心衰住院死亡率', targetValue: '≤5', unit: '%', isKey: true },
        ],
      },
      {
        sectionNumber: '2.4.3',
        sectionName: '社区获得性肺炎',
        description: '社区获得性肺炎单病种质量控制',
        indicators: [
          { code: '2.4.3.1', name: '抗生素使用前血培养率', category: '单病种', requirement: '首剂抗生素前血培养送检率', targetValue: '≥50', unit: '%', isKey: false },
          { code: '2.4.3.2', name: '抗生素使用前痰培养率', category: '单病种', requirement: '首剂抗生素前痰培养送检率', targetValue: '≥50', unit: '%', isKey: false },
          { code: '2.4.3.3', name: '氧合评价率', category: '单病种', requirement: '住院期间氧合评价率', targetValue: '≥95', unit: '%', isKey: true },
          { code: '2.4.3.4', name: '住院死亡率', category: '单病种', requirement: 'CAP住院死亡率', targetValue: '≤3', unit: '%', isKey: true },
        ],
      },
      {
        sectionNumber: '2.4.4',
        sectionName: '急性脑卒中',
        description: '急性脑卒中单病种质量控制',
        indicators: [
          { code: '2.4.4.1', name: 'DNT时间', category: '单病种', requirement: '入院到溶栓时间', targetValue: '≤60', unit: '分钟', isKey: true },
          { code: '2.4.4.2', name: '静脉溶栓率', category: '单病种', requirement: '缺血性卒中静脉溶栓率', targetValue: '≥20', unit: '%', isKey: true },
          { code: '2.4.4.3', name: '抗血小板药物使用率', category: '单病种', requirement: '出院抗血小板药物使用率', targetValue: '≥95', unit: '%', isKey: false },
          { code: '2.4.4.4', name: '吞咽功能评价率', category: '单病种', requirement: '住院期间吞咽功能评价率', targetValue: '≥90', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.4.5',
        sectionName: '剖宫产',
        description: '剖宫产术种质量控制',
        indicators: [
          { code: '2.4.5.1', name: '剖宫产指征明确率', category: '单病种', requirement: '剖宫产指征明确率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.4.5.2', name: '术前抗菌药物使用率', category: '单病种', requirement: '术前30-60分钟预防用药率', targetValue: '≥95', unit: '%', isKey: false },
          { code: '2.4.5.3', name: '术后并发症率', category: '单病种', requirement: '剖宫产术后并发症率', targetValue: '≤5', unit: '%', isKey: true },
          { code: '2.4.5.4', name: '新生儿Apgar评分记录率', category: '单病种', requirement: '新生儿Apgar评分记录率', targetValue: '100', unit: '%', isKey: false },
        ],
      },
      {
        sectionNumber: '2.4.6',
        sectionName: '髋关节置换术',
        description: '髋关节置换术种质量控制',
        indicators: [
          { code: '2.4.6.1', name: '术前预防抗菌药物使用率', category: '单病种', requirement: '术前30-60分钟预防用药率', targetValue: '100', unit: '%', isKey: true },
          { code: '2.4.6.2', name: '术后深静脉血栓预防率', category: '单病种', requirement: 'DVT预防措施落实率', targetValue: '≥95', unit: '%', isKey: true },
          { code: '2.4.6.3', name: '术后感染率', category: '单病种', requirement: '术后手术部位感染率', targetValue: '≤1', unit: '%', isKey: true },
          { code: '2.4.6.4', name: '术后假体脱位率', category: '单病种', requirement: '术后假体脱位率', targetValue: '≤2', unit: '%', isKey: false },
        ],
      },
    ],
  },
];
