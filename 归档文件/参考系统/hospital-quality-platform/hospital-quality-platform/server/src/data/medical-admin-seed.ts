// 大理州人民医院医务管理系统功能清单种子数据
// 来源: 大理州人民医院新清单.xlsx

export interface SubFunction {
  name: string;
  quote?: number;
  isYunnanFirst?: boolean;
  isRequired?: boolean;
}

export interface FunctionGroup {
  functionName: string;
  subFunctions: SubFunction[];
}

export interface ModuleData {
  version: 'basic' | 'flagship' | 'safety';
  moduleIndex: number;
  moduleName: string;
  moduleQuote: number;
  isRequired: boolean;
  functions: FunctionGroup[];
}

export const medicalAdminData: ModuleData[] = [
  // ==================== 基础版 ====================
  {
    version: 'basic', moduleIndex: 1, moduleName: '医政管理', moduleQuote: 18, isRequired: true,
    functions: [
      { functionName: '医师档案管理', subFunctions: [
        { name: '医师执业档案信息管理' },
        { name: '医师信息汇总统计' },
      ]},
      { functionName: '依法执业动态授权管理', subFunctions: [
        { name: '处方权管理' },
        { name: '抗菌药品分级授权' },
        { name: '手术分级授权' },
        { name: '特殊技能操作授权(麻醉、内镜、介入、检验、病理、放射、输血等)' },
        { name: '新技术新业务授权' },
        { name: '精神类、麻醉类、毒性药品授权管理' },
        { name: '抗肿瘤、激素类药品授权' },
        { name: '权限到期提醒' },
        { name: '权限回收与暂停' },
        { name: '动态授权效期设置' },
        { name: '动态授权记录分析' },
      ]},
      { functionName: '重点授权', subFunctions: [
        { name: '重大（特殊）手术授权' },
        { name: '重点输血授权' },
        { name: '非计划再手术授权' },
      ]},
      { functionName: '医师考核管理', subFunctions: [
        { name: '医师个人年度技术评价', quote: 2.5 },
        { name: '新职工轮转考核' },
        { name: '离退休人员返聘考核' },
      ]},
      { functionName: '排班管理', subFunctions: [
        { name: '临床住院医生排班管理', quote: 1.5 },
        { name: '医技科室排班管理' },
        { name: '医疗总值班排班管理' },
        { name: '院内大会诊排班管理' },
        { name: '排班统计分析' },
      ]},
      { functionName: '会诊管理', subFunctions: [
        { name: '外请专家会诊管理', quote: 1 },
        { name: '院内大会诊' },
        { name: '大会诊消息通知' },
        { name: '外出会诊管理' },
        { name: '会诊数据分析' },
      ]},
      { functionName: 'MDT管理', subFunctions: [
        { name: 'MDT会诊申请', quote: 0.5 },
        { name: 'MDT多级审批' },
      ]},
      { functionName: '医疗人员动态管理', subFunctions: [
        { name: '医疗队管理', quote: 0.5 },
        { name: '下乡管理' },
        { name: '外出进修管理' },
        { name: '人员动态分析' },
      ]},
      { functionName: '放射人员管理', subFunctions: [
        { name: '放射人员基本信息与资质管理', quote: 0.5 },
        { name: '放射人员个人剂量数据监测' },
      ]},
      { functionName: '委员会管理', subFunctions: [
        { name: '委员会基本信息管理', quote: 0.5 },
        { name: '工作计划管理' },
        { name: '委员会会议记录管理' },
      ]},
      { functionName: '文件制度管理', subFunctions: [
        { name: '医疗制度类别管理', quote: 0.5 },
        { name: '医疗制度文件管理' },
        { name: '上下级通知文件管理' },
        { name: '公文文件管理' },
      ]},
      { functionName: '满意度调查管理', subFunctions: [
        { name: '满意度调查问卷配置', quote: 0.5 },
        { name: '满意度调查问卷填写' },
        { name: '满意度调查数据分析' },
      ]},
    ],
  },
  {
    version: 'basic', moduleIndex: 2, moduleName: '医疗质量管理', moduleQuote: 10.5, isRequired: true,
    functions: [
      { functionName: '科级质量督查', subFunctions: [
        { name: '质控重点内容发布' },
        { name: '科室自查' },
        { name: '不合理行为自查' },
        { name: '督查结果反馈与整改' },
      ]},
      { functionName: '院级质量督查', subFunctions: [
        { name: '院级定期质控督查' },
        { name: '定期检查结果报告' },
        { name: '定期检查问题及整改要求反馈' },
        { name: '科室原因分析与整改' },
        { name: '医务部门评价' },
      ]},
      { functionName: '专项质量检查', subFunctions: [
        { name: '各类临时/专项质量检查与评分' },
        { name: '查问题及整改要求反馈' },
        { name: '科室原因分析与整改' },
        { name: '医务部门评价' },
      ]},
      { functionName: '核心记录本', subFunctions: [
        { name: '死亡病例讨论、疑难病例讨论、术前讨论、转科记录等临床十大核心记录本线上记录管理', quote: 1 },
      ]},
      { functionName: '督查结果分析', subFunctions: [
        { name: '督查结果汇总', isRequired: true },
        { name: '督查问题分析' },
        { name: '督查评分分析' },
      ]},
      { functionName: '督查模板维护', subFunctions: [
        { name: '自定义检查项目维护' },
        { name: '自定义检查分类维护' },
        { name: '自定义检查模板（表单）维护' },
      ]},
    ],
  },
  {
    version: 'basic', moduleIndex: 3, moduleName: '医疗技术管理', moduleQuote: 0, isRequired: false,
    functions: [
      { functionName: '手术分级管理', subFunctions: [{ name: '手术分级目录管理' }] },
      { functionName: '新技术、新项目管理', subFunctions: [
        { name: '新技术新项目立项管理' },
        { name: '新技术新项目委员会审批' },
        { name: '新技术新项目医师授权' },
        { name: '新技术新项目阶段性考察' },
        { name: '新技术新项目评定' },
      ]},
    ],
  },
  {
    version: 'basic', moduleIndex: 4, moduleName: '医务管理移动端', moduleQuote: 1.5, isRequired: false,
    functions: [
      { functionName: '医师授权审批', subFunctions: [{ name: '医师各类依法执业权限审批' }] },
      { functionName: '院级质量督查', subFunctions: [{ name: '院级定期质控督查' }] },
      { functionName: '专项质量检查', subFunctions: [{ name: '各类临时/专项质量检查与评分' }] },
      { functionName: '排班查看', subFunctions: [{ name: '排班数据查看' }] },
      { functionName: '档案查看', subFunctions: [{ name: '医师个人档案维护' }] },
    ],
  },
  {
    version: 'basic', moduleIndex: 8, moduleName: '数据集成', moduleQuote: 0, isRequired: false,
    functions: [
      { functionName: '院内系统数据集成对接', subFunctions: [{ name: '与院内HIS、集成平台、病案首页等第三方系统进行数据对接' }] },
    ],
  },

  // ==================== 旗舰版 ====================
  {
    version: 'flagship', moduleIndex: 1, moduleName: '医政管理', moduleQuote: 0, isRequired: true,
    functions: [
      { functionName: '医师档案管理', subFunctions: [
        { name: '医师执业档案信息管理', isYunnanFirst: true },
        { name: '医师信息汇总统计', isYunnanFirst: true },
      ]},
      { functionName: '依法执业动态授权管理', subFunctions: [
        { name: '处方权管理' },
        { name: '抗菌药品分级授权' },
        { name: '手术分级授权', isYunnanFirst: true },
        { name: '特殊技能操作授权(麻醉、内镜、介入、检验、病理、放射、输血等)' },
        { name: '新技术新业务授权' },
        { name: '限制类医疗技术授权' },
        { name: '高风险医疗技术授权' },
        { name: '精神类、麻醉类、毒性药品授权管理' },
        { name: '抗肿瘤、激素类药品授权' },
        { name: '权限到期提醒' },
        { name: '权限回收与暂停' },
        { name: '动态授权规则设置' },
        { name: '动态授权记录分析' },
      ]},
      { functionName: '重点授权', subFunctions: [
        { name: '重大（特殊）手术授权', isYunnanFirst: true },
        { name: '重点输血授权', isYunnanFirst: true },
        { name: '非计划再手术授权（医疗本登记）', isYunnanFirst: true },
      ]},
      { functionName: '医师考核管理', subFunctions: [
        { name: '医师个人年度技术评价' },
        { name: '新职工轮转考核', isYunnanFirst: true },
        { name: '离退休人员返聘考核' },
        { name: '医师日常行为记分' },
        { name: '医师综合记分规则设置' },
      ]},
      { functionName: '排班管理', subFunctions: [
        { name: '临床住院医生排班管理' },
        { name: '医技科室排班管理' },
        { name: '医疗总值班排班管理' },
        { name: '院内大会诊排班管理' },
        { name: '医疗总值班', isYunnanFirst: true },
        { name: '排班统计分析' },
      ]},
      { functionName: '会诊管理', subFunctions: [
        { name: '外请专家会诊管理', isYunnanFirst: true },
        { name: '院内大会诊', isYunnanFirst: true },
        { name: '大会诊消息通知', isYunnanFirst: true },
        { name: '外出会诊管理', isYunnanFirst: true },
        { name: '会诊数据分析', isYunnanFirst: true },
      ]},
      { functionName: 'MDT管理', subFunctions: [
        { name: 'MDT会诊申请' },
        { name: 'MDT多级审批' },
        { name: 'MDT讨论过程管理' },
        { name: 'MDT诊后随访' },
      ]},
      { functionName: '医疗人员动态管理', subFunctions: [
        { name: '医疗队管理', isYunnanFirst: true },
        { name: '下乡管理', isYunnanFirst: true },
        { name: '外出进修管理', isYunnanFirst: true },
        { name: '人员动态分析', isYunnanFirst: true },
      ]},
      { functionName: '放射人员管理', subFunctions: [
        { name: '放射人员基本信息与资质管理' },
        { name: '放射人员个人剂量数据监测' },
      ]},
      { functionName: '委员会管理', subFunctions: [
        { name: '委员会基本信息管理' },
        { name: '工作计划管理' },
        { name: '委员会会议记录管理' },
      ]},
      { functionName: '文件制度管理', subFunctions: [
        { name: '医疗制度类别管理' },
        { name: '医疗制度文件管理' },
        { name: '上下级通知文件管理' },
        { name: '公文文件管理' },
      ]},
      { functionName: '满意度调查管理', subFunctions: [
        { name: '满意度调查问卷配置', isYunnanFirst: true },
        { name: '满意度调查问卷填写', isYunnanFirst: true },
        { name: '满意度调查数据分析', isYunnanFirst: true },
      ]},
      { functionName: '政策法规', subFunctions: [
        { name: '国家级卫健委政策浏览', isYunnanFirst: true },
        { name: '各省级卫健委政策浏览', isYunnanFirst: true },
      ]},
      { functionName: '医德医风管理', subFunctions: [
        { name: '医德医风考核项目配置', isYunnanFirst: true },
        { name: '医德医风考评管理', isYunnanFirst: true },
        { name: '医德医风档案生成', isYunnanFirst: true },
        { name: '医德医风评分查询', isYunnanFirst: true },
      ]},
    ],
  },
  {
    version: 'flagship', moduleIndex: 2, moduleName: '医疗质量管理', moduleQuote: 0, isRequired: true,
    functions: [
      { functionName: '科级质量督查', subFunctions: [
        { name: '质控重点内容发布', isYunnanFirst: true },
        { name: '科室自查', isYunnanFirst: true },
        { name: '不合理行为自查', isYunnanFirst: true },
        { name: '督查结果反馈与整改', isYunnanFirst: true },
        { name: '科室自查PDCA报告', isYunnanFirst: true },
        { name: '总值班查房', isYunnanFirst: true },
        { name: '院领导夜查房', isYunnanFirst: true },
        { name: '季度查房', isYunnanFirst: true },
        { name: '月度查房', isYunnanFirst: true },
        { name: '临床夜查房', isYunnanFirst: true },
        { name: '督导检查查房', isYunnanFirst: true },
      ]},
      { functionName: '督查计划与任务安排', subFunctions: [
        { name: '督查计划制定', isYunnanFirst: true },
        { name: '督查任务安排', isYunnanFirst: true },
      ]},
      { functionName: '院级质量督查', subFunctions: [
        { name: '院级定期质控督查', isYunnanFirst: true },
        { name: '定期检查结果报告', isYunnanFirst: true },
        { name: '定期检查问题及整改要求反馈', isYunnanFirst: true },
        { name: '科室原因分析与整改', isYunnanFirst: true },
        { name: '医务部门评价', isYunnanFirst: true },
        { name: '定期检查PDCA报告', isYunnanFirst: true },
      ]},
      { functionName: '专项质量检查', subFunctions: [
        { name: '各类临时/专项质量检查与评分', isYunnanFirst: true },
        { name: '查问题及整改要求反馈', isYunnanFirst: true },
        { name: '科室原因分析与整改', isYunnanFirst: true },
        { name: '医务部门评价', isYunnanFirst: true },
        { name: '专项检查PDCA报告', isYunnanFirst: true },
      ]},
      { functionName: '核心记录本', subFunctions: [
        { name: '死亡病例讨论、疑难病例讨论、术前讨论、转科记录等临床十大核心记录本线上记录管理', isYunnanFirst: true },
      ]},
      { functionName: '督查结果分析', subFunctions: [
        { name: '督查结果汇总', isYunnanFirst: true },
        { name: '督查问题分析', isYunnanFirst: true },
        { name: '督查评分分析' },
      ]},
      { functionName: '督查模板维护', subFunctions: [
        { name: '自定义检查项目维护' },
        { name: '自定义检查分类维护' },
        { name: '自定义检查模板（表单）维护' },
      ]},
    ],
  },
  {
    version: 'flagship', moduleIndex: 3, moduleName: '医疗技术管理', moduleQuote: 0, isRequired: false,
    functions: [
      { functionName: '手术分级管理', subFunctions: [{ name: '手术分级目录维护' }] },
      { functionName: '新技术、新项目管理', subFunctions: [
        { name: '新技术新项目立项管理' },
        { name: '新技术新项目委员会审批' },
        { name: '新技术新项目医师授权' },
        { name: '新技术新项目阶段性考察' },
        { name: '新技术新项目评定' },
      ]},
      { functionName: '限制类医疗技术管理', subFunctions: [
        { name: '限制类医疗技术目录管理' },
        { name: '限制类医疗技术申请、审批' },
        { name: '限制类医疗技术医师授权' },
        { name: '限制类医疗技术临床应用数据统计分析' },
        { name: '限制类医疗技术应用效果评价' },
      ]},
      { functionName: '中医医疗技术管理', subFunctions: [
        { name: '中医医疗技术目录管理' },
        { name: '中医医疗技术临床应用数据统计分析' },
        { name: '中医医疗技术应用效果评价' },
      ]},
    ],
  },
  {
    version: 'flagship', moduleIndex: 4, moduleName: '培训考试管理', moduleQuote: 0, isRequired: false,
    functions: [
      { functionName: '课程中心', subFunctions: [
        { name: '课程管理(创建课程、视频、图文等格式课件上传)' },
        { name: '课后习题设置' },
        { name: '课程学习(在线学习，自动记录学习时长)' },
        { name: '课后答题、自动阅卷' },
      ]},
      { functionName: '考试中心', subFunctions: [
        { name: '在线考试' },
        { name: '补考' },
        { name: '题库分类管理' },
        { name: '题库管理(各类型题目维护与导入)' },
        { name: '卷库管理(多种组卷模式、防作弊模式)' },
        { name: '答卷管理(自动阅卷、评分)' },
        { name: '考试成绩统计' },
      ]},
      { functionName: '知识库中心', subFunctions: [
        { name: '知识库(视频图文知识库查看、收藏、下载)' },
        { name: '知识库管理(个人知识库维护及分享)' },
      ]},
    ],
  },
  {
    version: 'flagship', moduleIndex: 5, moduleName: '医务管理移动端', moduleQuote: 0, isRequired: false,
    functions: [
      { functionName: '医师授权审批', subFunctions: [{ name: '医师各类依法执业权限审批' }] },
      { functionName: '定期检查', subFunctions: [{ name: '各类科室的定期现场检查' }] },
      { functionName: '专项质量检查', subFunctions: [{ name: '专项质量检查' }] },
      { functionName: '排班查看', subFunctions: [{ name: '个人排班查看' }] },
      { functionName: '档案查看', subFunctions: [{ name: '医师个人档案查看' }] },
    ],
  },
  {
    version: 'flagship', moduleIndex: 6, moduleName: '智能简报', moduleQuote: 0, isRequired: false,
    functions: [
      { functionName: '工作简报模板配置', subFunctions: [{ name: '工作简报模板配置、数据源配置' }] },
      { functionName: '数据采集', subFunctions: [{ name: '医疗工作简报数据自动采集' }] },
      { functionName: '医疗工作简报生成', subFunctions: [{ name: '医疗工作简报自动生成、导出' }] },
    ],
  },

  // ==================== 医疗安全 ====================
  {
    version: 'safety', moduleIndex: 1, moduleName: '不良事件管理', moduleQuote: 0, isRequired: true,
    functions: [
      { functionName: '知识库管理', subFunctions: [{ name: '内置不良事件原因知识库、对策知识库' }] },
      { functionName: '事件上报', subFunctions: [{ name: '不良事件上报、审核；各类事件上报模板；图形化点选上报' }] },
      { functionName: '事件分析管理', subFunctions: [{ name: 'RCA分析，真因标注，鱼骨图、系统图、分支图；事件状态、进度管理' }] },
      { functionName: '事件整改管理', subFunctions: [{ name: '事件整改指派、实施、评价、病人转归记录、PDCA追踪、科室评价' }] },
      { functionName: '事件分享管理', subFunctions: [{ name: '根据不同科室、不同角色实现事件内容脱敏选择性分享' }] },
      { functionName: '不良事件统计分析', subFunctions: [{ name: '上报、分析、整改数据统计分析，形成决策报表；各类图形化分析' }] },
      { functionName: '移动端不良事件APP', subFunctions: [{ name: '移动端APP，事件上报、审核，事件查询' }] },
      { functionName: '事件配置管理', subFunctions: [{ name: '事件分类、后果、名称、内容、时效性、原因对策配置、消息推送等配置，上报表单自定义配置' }] },
    ],
  },
  {
    version: 'safety', moduleIndex: 2, moduleName: '医疗纠纷管理', moduleQuote: 0, isRequired: true,
    functions: [
      { functionName: '医疗纠纷流程与内容配置', subFunctions: [{ name: '纠纷处理流程自定义配置；各阶段表单自定义配置' }] },
      { functionName: '投诉信访管理', subFunctions: [{ name: '投诉纠纷案件登记；上级转办案件登记' }] },
      { functionName: '院内调查管理', subFunctions: [{ name: '案件分发到各相关科室调查，多科室协同调查处理' }] },
      { functionName: '医调委管理', subFunctions: [{ name: '医调委处理过程管理' }] },
      { functionName: '医学会鉴定管理', subFunctions: [{ name: '医学会鉴定过程管理' }] },
      { functionName: '司法诉讼管理', subFunctions: [{ name: '司法诉讼过程记录管理' }] },
      { functionName: '调解协议管理', subFunctions: [{ name: '调解协议管理' }] },
      { functionName: '纠纷赔付管理', subFunctions: [{ name: '纠纷赔付过程、赔付金额申请审批管理' }] },
      { functionName: '纠纷归档管理', subFunctions: [{ name: '案件归档处理，案件下载管理' }] },
      { functionName: '原因分析', subFunctions: [{ name: '内置原因分析知识库，自动生成鱼骨图' }] },
      { functionName: '整改管理', subFunctions: [{ name: '科室整改计划、整改过程、整改效果管理' }] },
      { functionName: '纠纷提醒管理', subFunctions: [{ name: '纠纷处理过程各阶段消息提醒' }] },
      { functionName: '风险人员管理', subFunctions: [{ name: '风险人员（黑名单）人员管理' }] },
      { functionName: '医疗纠纷统计分析', subFunctions: [{ name: '案件统计、赔付统计、原因统计分析、科室投诉纠纷量对比、趋势分析、司法诉讼量统计等' }] },
    ],
  },
  {
    version: 'safety', moduleIndex: 3, moduleName: '医疗风险管理', moduleQuote: 0, isRequired: true,
    functions: [
      { functionName: '风险预警模型', subFunctions: [{ name: '建立医疗风险预警模型，包含预警参数配置、权重配置、分值配置' }] },
      { functionName: '风险预警参数', subFunctions: [{ name: '系统内置患者各种维度的风险参数，支持自定义' }] },
      { functionName: 'AI自主学习', subFunctions: [{ name: '内置AI自主学习能力；根据大数据自主学习，自主完善风险指标和计算方法' }] },
      { functionName: '预警级别设置', subFunctions: [{ name: '自定义预警级别及各级别颜色' }] },
      { functionName: '风险预警', subFunctions: [{ name: '系统自动提取中高风险患者，自动发送预警短信给相关负责人' }] },
      { functionName: '风险干预方案配置', subFunctions: [{ name: '自定义配置干预处理方案、模板' }] },
      { functionName: '风险干预处理', subFunctions: [{ name: '对预警病人进行干预、处理、反馈的闭环处理流程' }] },
      { functionName: '患者画像', subFunctions: [{ name: '展示风险患者360度画像' }] },
      { functionName: '风险分析', subFunctions: [{ name: '按全院、科室、患者进行统计分析；支持各种图形化方式分析' }] },
    ],
  },
];
