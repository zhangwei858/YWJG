import { db, initDB } from './db.js';
import { medicalAdminData } from './data/medical-admin-seed.js';
import { accreditationData } from './data/accreditation-seed.js';

export function seedData() {
  initDB();

  // 检查是否已有数据
  const count = db.prepare('SELECT COUNT(*) as c FROM hospitals').get() as { c: number };
  if (count.c > 0) return;

  const insert = db.transaction(() => {
    // ========== 医院 ==========
    const hospitals = [
      { name: '市中心人民医院', level: '三甲', type: '综合医院', bed_count: 2500 },
      { name: '市第二中医院', level: '三甲', type: '中医医院', bed_count: 1800 },
      { name: '区中心医院', level: '二甲', type: '综合医院', bed_count: 800 },
      { name: '县人民医院医共体', level: '医共体', type: '医共体牵头医院', bed_count: 1200 },
    ];
    const hospStmt = db.prepare('INSERT INTO hospitals (name, level, type, bed_count) VALUES (?,?,?,?)');
    hospitals.forEach(h => hospStmt.run(h.name, h.level, h.type, h.bed_count));

    // ========== 科室 ==========
    const deptData: Record<number, [string, string][]> = {
      1: [['心血管内科','内科'],['呼吸内科','内科'],['消化内科','内科'],['神经内科','内科'],['骨科','外科'],['普外科','外科'],['神经外科','外科'],['泌尿外科','外科'],['妇科','外科'],['重症医学科','重症'],['急诊科','急诊'],['检验科','医技'],['放射科','医技'],['药剂科','医技'],['手术室','医技']],
      2: [['内科','内科'],['外科','外科'],['骨伤科','外科'],['针灸推拿科','医技'],['急诊科','急诊'],['检验科','医技'],['药剂科','医技']],
      3: [['内科','内科'],['外科','外科'],['妇产科','外科'],['急诊科','急诊'],['检验科','医技'],['药剂科','医技']],
      4: [['内科','内科'],['外科','外科'],['儿科','内科'],['急诊科','急诊'],['检验科','医技'],['药剂科','医技']],
    };
    const deptStmt = db.prepare('INSERT INTO departments (hospital_id, name, category) VALUES (?,?,?)');
    for (const [hid, depts] of Object.entries(deptData)) {
      depts.forEach(([name, cat]) => deptStmt.run(Number(hid), name, cat));
    }

    // ========== 18项核心制度 ==========
    const coreSystems = [
      { name: '首诊负责制度', category: '诊疗核心', description: '首位接诊医师对患者诊疗全过程负责', requirement: '首诊医师不得推诿患者，需完成初步诊疗或妥善转诊' },
      { name: '三级查房制度', category: '诊疗核心', description: '住院患者实行三级医师查房', requirement: '主任/副主任医师每周查房不少于2次，主治医师每日查房，住院医师每日至少2次' },
      { name: '会诊制度', category: '诊疗核心', description: '疑难病例多学科协作诊疗', requirement: '急会诊10分钟内到达，普通会诊24小时内完成' },
      { name: '分级护理制度', category: '护理核心', description: '根据病情实施特级、一级、二级、三级护理', requirement: '按护理级别落实巡视和护理措施' },
      { name: '值班和交接班制度', category: '管理核心', description: '保证医疗连续性', requirement: '值班医师在岗在位，交接班有书面记录' },
      { name: '疑难病例讨论制度', category: '诊疗核心', description: '对疑难危重病例集体讨论', requirement: '每周至少1次，由科主任主持' },
      { name: '急危重患者抢救制度', category: '诊疗核心', description: '危重患者及时抢救', requirement: '抢救记录6小时内补记' },
      { name: '术前讨论制度', category: '手术核心', description: '手术前集体评估讨论', requirement: '三、四级手术必须术前讨论' },
      { name: '死亡病例讨论制度', category: '诊疗核心', description: '对死亡病例进行讨论分析', requirement: '一周内完成讨论并记录' },
      { name: '查对制度', category: '安全核心', description: '执行医嘱、操作时严格查对', requirement: '三查七对，特殊药物双人核对' },
      { name: '手术安全核查制度', category: '手术核心', description: '手术三方核查（麻醉前、手术前、离室前）', requirement: '每台手术必须完成三次核查签字' },
      { name: '手术分级管理制度', category: '手术核心', description: '按医师资质实施相应级别手术', requirement: '手术权限动态管理，定期评估' },
      { name: '新技术新项目准入制度', category: '管理核心', description: '新技术临床应用准入管理', requirement: '须经伦理委员会和医疗质量委员会审批' },
      { name: '危急值报告制度', category: '安全核心', description: '危急检验/检查结果及时报告处理', requirement: '电话报告后10分钟内处理并记录' },
      { name: '病历管理制度', category: '管理核心', description: '病历书写、保存、借阅管理', requirement: '运行病历24小时内完成首次病程，归档病历7个工作日内完成' },
      { name: '抗菌药物分级管理制度', category: '药事核心', description: '抗菌药物按非限制/限制/特殊使用分级管理', requirement: '特殊使用级抗菌药物须经审批' },
      { name: '临床用血管理制度', category: '安全核心', description: '规范临床用血申请和审批', requirement: '用血量>800ml须报批，成分输血率≥90%' },
      { name: '信息安全管理制度', category: '管理核心', description: '患者信息安全和隐私保护', requirement: '严格权限管理，禁止泄露患者隐私' },
    ];
    const csStmt = db.prepare('INSERT INTO core_systems (name, category, description, requirement) VALUES (?,?,?,?)');
    coreSystems.forEach(s => csStmt.run(s.name, s.category, s.description, s.requirement));

    // ========== 核心制度执行记录 ==========
    const statuses = ['执行中', '执行中', '执行中', '执行中', '待落实', '执行中', '执行中', '不合规'];
    const execStmt = db.prepare(`INSERT INTO core_system_executions (system_id, hospital_id, department_id, status, completion_rate, responsible_person, last_check_date, issues)
      VALUES (?,?,?,?,?,?,?,?)`);
    const doctors = ['张明远', '李建国', '王淑芳', '刘德海', '陈晓东', '赵玉兰', '周志强', '吴慧敏', '孙立新', '郑文博'];
    for (let hid = 1; hid <= 4; hid++) {
      const depts = db.prepare('SELECT id FROM departments WHERE hospital_id=?').all(hid) as { id: number }[];
      for (let sid = 1; sid <= 18; sid++) {
        // 每个医院每个制度在3-5个科室有执行记录
        const sampleDepts = depts.sort(() => Math.random() - 0.5).slice(0, Math.min(5, depts.length));
        sampleDepts.forEach(d => {
          const status = statuses[Math.floor(Math.random() * statuses.length)];
          const rate = status === '执行中' ? 85 + Math.random() * 15 : status === '待落实' ? 50 + Math.random() * 30 : 30 + Math.random() * 40;
          const issues = status === '不合规' ? '执行记录不完整，需整改' : status === '待落实' ? '部分环节未落实到位' : null;
          const checkDate = `2026-0${1 + Math.floor(Math.random() * 7)}-${10 + Math.floor(Math.random() * 18)}`;
          execStmt.run(sid, hid, d.id, status, Math.round(rate * 10) / 10, doctors[Math.floor(Math.random() * doctors.length)], checkDate, issues);
        });
      }
    }

    // ========== 三级查房记录 ==========
    const roundLevels = ['一级查房(住院医师)', '二级查房(主治医师)', '三级查房(主任/副主任医师)'];
    const wrStmt = db.prepare(`INSERT INTO ward_rounds (hospital_id, department_id, round_level, doctor_name, patient_count, round_date, record_quality, issues, status)
      VALUES (?,?,?,?,?,?,?,?,?)`);
    for (let hid = 1; hid <= 4; hid++) {
      const depts = db.prepare('SELECT id, name FROM departments WHERE hospital_id=?').all(hid) as { id: number; name: string }[];
      depts.forEach(d => {
        for (let i = 0; i < 8; i++) {
          const level = roundLevels[Math.floor(Math.random() * 3)];
          const quality = 80 + Math.random() * 20;
          const issues = quality < 88 ? '查房记录欠规范，部分内容不完整' : null;
          const month = String(1 + Math.floor(Math.random() * 7)).padStart(2, '0');
          const day = String(1 + Math.floor(Math.random() * 28)).padStart(2, '0');
          wrStmt.run(hid, d.id, level, doctors[Math.floor(Math.random() * doctors.length)],
            5 + Math.floor(Math.random() * 20), `2026-${month}-${day}`, Math.round(quality * 10) / 10, issues, '已完成');
        }
      });
    }

    // ========== 病历质量 ==========
    const recordTypes = ['运行病历', '归档病历'];
    const mrStmt = db.prepare(`INSERT INTO medical_records (hospital_id, department_id, record_type, patient_name, score, defect_count, defects, checker, check_date, status)
      VALUES (?,?,?,?,?,?,?,?,?,?)`);
    const patients = ['王XX', '李XX', '张XX', '刘XX', '陈XX', '杨XX', '黄XX', '赵XX', '周XX', '吴XX', '徐XX', '孙XX'];
    const defectTypes = ['主诉描述不规范', '诊断依据不充分', '治疗方案不完整', '病程记录不及时', '签名不规范', '知情同意书缺失'];
    for (let hid = 1; hid <= 4; hid++) {
      const depts = db.prepare('SELECT id FROM departments WHERE hospital_id=?').all(hid) as { id: number }[];
      depts.forEach(d => {
        for (let i = 0; i < 12; i++) {
          const score = 75 + Math.random() * 25;
          const defectCount = score < 85 ? 1 + Math.floor(Math.random() * 4) : Math.random() > 0.6 ? 1 : 0;
          const defects = defectCount > 0 ? defectTypes.sort(() => Math.random() - 0.5).slice(0, defectCount).join('；') : null;
          const status = score >= 90 ? '甲级' : score >= 80 ? '乙级' : '丙级';
          const month = String(1 + Math.floor(Math.random() * 7)).padStart(2, '0');
          const day = String(1 + Math.floor(Math.random() * 28)).padStart(2, '0');
          mrStmt.run(hid, d.id, recordTypes[Math.floor(Math.random() * 2)], patients[Math.floor(Math.random() * patients.length)],
            Math.round(score * 10) / 10, defectCount, defects, doctors[Math.floor(Math.random() * doctors.length)],
            `2026-${month}-${day}`, status);
        }
      });
    }

    // ========== 手术管理 ==========
    const surgeryNames = ['阑尾切除术', '胆囊切除术', '骨折内固定术', '甲状腺切除术', '疝修补术', '胃部分切除术', '结肠切除术', '关节置换术', '椎间盘摘除术', '剖宫产术', '子宫切除术', '前列腺切除术'];
    const surgeryLevels = ['一级手术', '二级手术', '三级手术', '四级手术'];
    const anesthesiaTypes = ['全麻', '腰麻', '硬膜外麻醉', '局部麻醉', '臂丛麻醉'];
    const sgStmt = db.prepare(`INSERT INTO surgeries (hospital_id, department_id, surgery_name, surgery_level, surgeon, surgery_date, safety_checklist, anesthesia_type, status, complications)
      VALUES (?,?,?,?,?,?,?,?,?,?)`);
    for (let hid = 1; hid <= 4; hid++) {
      const depts = db.prepare('SELECT id, category FROM departments WHERE hospital_id=?').all(hid) as { id: number; category: string }[];
      const surgeryDepts = depts.filter(d => d.category === '外科' || d.category === '重症');
      surgeryDepts.forEach(d => {
        for (let i = 0; i < 15; i++) {
          const level = surgeryLevels[Math.floor(Math.random() * 4)];
          const checklist = Math.random() > 0.08 ? 1 : 0;
          const complications = Math.random() > 0.92 ? '术后感染' : null;
          const month = String(1 + Math.floor(Math.random() * 7)).padStart(2, '0');
          const day = String(1 + Math.floor(Math.random() * 28)).padStart(2, '0');
          sgStmt.run(hid, d.id, surgeryNames[Math.floor(Math.random() * surgeryNames.length)], level,
            doctors[Math.floor(Math.random() * doctors.length)], `2026-${month}-${day}`, checklist,
            anesthesiaTypes[Math.floor(Math.random() * anesthesiaTypes.length)], '已完成', complications);
        }
      });
    }

    // ========== 合理用药 ==========
    const drugCategories = ['抗菌药物', '质子泵抑制剂', '营养类药物', '抗肿瘤药物', '中药注射剂', '重点监控药品'];
    const duStmt = db.prepare(`INSERT INTO drug_usages (hospital_id, department_id, drug_category, usage_rate, ddd_value, audit_count, unreasonable_count, record_month, status)
      VALUES (?,?,?,?,?,?,?,?,?)`);
    for (let hid = 1; hid <= 4; hid++) {
      const depts = db.prepare('SELECT id FROM departments WHERE hospital_id=?').all(hid) as { id: number }[];
      for (let month = 1; month <= 7; month++) {
        depts.forEach(d => {
          drugCategories.forEach(cat => {
            const usageRate = Math.round((20 + Math.random() * 60) * 10) / 10;
            const ddd = Math.round((30 + Math.random() * 50) * 10) / 10;
            const audit = 20 + Math.floor(Math.random() * 80);
            const unreasonable = Math.floor(audit * Math.random() * 0.2);
            const status = unreasonable / audit > 0.1 ? '预警' : '正常';
            duStmt.run(hid, d.id, cat, usageRate, ddd, audit, unreasonable, `2026-${String(month).padStart(2,'0')}`, status);
          });
        });
      }
    }

    // ========== 质量指标 ==========
    const indicators = [
      { name: '床位使用率', category: '效率指标', unit: '%', target: 93, threshold: 85, direction: '适中', description: '实际占用总床日数/编制床日数', source: '国家卫健委' },
      { name: '平均住院日', category: '效率指标', unit: '天', target: 8.0, threshold: 10.0, direction: '越低越好', description: '出院者占用总床日数/出院人数', source: '国家卫健委' },
      { name: '病历甲级率', category: '质量指标', unit: '%', target: 95, threshold: 90, direction: '越高越好', description: '甲级病案数/抽查病案总数', source: '等级医院评审' },
      { name: '手术安全核查执行率', category: '安全指标', unit: '%', target: 100, threshold: 95, direction: '越高越好', description: '执行安全核查手术数/手术总数', source: '国家卫健委' },
      { name: '抗菌药物使用强度', category: '药事指标', unit: 'DDDs/100床日', target: 40, threshold: 50, direction: '越低越好', description: 'DDDs×100/同期出院总床日数', source: '国家卫健委' },
      { name: 'I类切口预防用药率', category: '药事指标', unit: '%', target: 30, threshold: 50, direction: '越低越好', description: 'I类切口预防使用抗菌药物例数/同期I类切口手术总数', source: '国家卫健委' },
      { name: '院内感染发生率', category: '安全指标', unit: '%', target: 3.0, threshold: 5.0, direction: '越低越好', description: '院内感染例数/出院人数', source: '国家卫健委' },
      { name: '压疮发生率', category: '护理指标', unit: '%', target: 0.5, threshold: 1.0, direction: '越低越好', description: '压疮发生人数/住院人数', source: '护理质控' },
      { name: '非计划重返手术室率', category: '安全指标', unit: '%', target: 0.5, threshold: 1.5, direction: '越低越好', description: '非计划重返手术室例数/手术总数', source: '国家卫健委' },
      { name: '31天再入院率', category: '质量指标', unit: '%', target: 4.0, threshold: 6.0, direction: '越低越好', description: '31天内再入院人数/出院人数', source: '国家卫健委' },
      { name: '危急值报告及时率', category: '安全指标', unit: '%', target: 100, threshold: 95, direction: '越高越好', description: '及时报告危急值数/危急值总数', source: '等级医院评审' },
      { name: '三级查房完成率', category: '质量指标', unit: '%', target: 100, threshold: 90, direction: '越高越好', description: '规范完成三级查房数/应查房总数', source: '等级医院评审' },
      { name: '门诊人均费用', category: '效率指标', unit: '元', target: 280, threshold: 350, direction: '越低越好', description: '门诊总收入/门诊人次', source: '国家卫健委' },
      { name: '住院人均费用', category: '效率指标', unit: '元', target: 9500, threshold: 12000, direction: '越低越好', description: '住院总收入/出院人数', source: '国家卫健委' },
      { name: '药占比', category: '药事指标', unit: '%', target: 30, threshold: 35, direction: '越低越好', description: '药品收入/医疗收入', source: '国家卫健委' },
      { name: '患者满意度', category: '服务指标', unit: '%', target: 95, threshold: 90, direction: '越高越好', description: '满意人次/调查总人次', source: '第三方调查' },
    ];
    const indStmt = db.prepare('INSERT INTO indicators (name, category, unit, target_value, warning_threshold, direction, description, source) VALUES (?,?,?,?,?,?,?,?)');
    indicators.forEach(i => indStmt.run(i.name, i.category, i.unit, i.target, i.threshold, i.direction, i.description, i.source));

    // ========== 指标数据记录（按月） ==========
    const irStmt = db.prepare(`INSERT INTO indicator_records (indicator_id, hospital_id, department_id, value, period, record_date) VALUES (?,?,?,?,?,?)`);
    const months = ['2026-01', '2026-02', '2026-03', '2026-04', '2026-05', '2026-06', '2026-07'];
    for (let indId = 1; indId <= indicators.length; indId++) {
      const ind = indicators[indId - 1];
      for (let hid = 1; hid <= 4; hid++) {
        // 院级数据
        let baseVal = ind.target + (Math.random() - 0.5) * Math.abs(ind.target * 0.15);
        months.forEach((m, idx) => {
          const trend = ind.direction === '越低越好' ? -idx * 0.5 : idx * 0.3;
          let val = baseVal + trend + (Math.random() - 0.5) * Math.abs(ind.target * 0.08);
          val = Math.round(val * 100) / 100;
          irStmt.run(indId, hid, null, val, m, `${m}-15`);
        });
        // 科室级数据（随机3个科室）
        const depts = db.prepare('SELECT id FROM departments WHERE hospital_id=?').all(hid) as { id: number }[];
        const sampleDepts = depts.sort(() => Math.random() - 0.5).slice(0, 3);
        sampleDepts.forEach(d => {
          months.forEach(m => {
            let val = ind.target + (Math.random() - 0.5) * Math.abs(ind.target * 0.25);
            val = Math.round(val * 100) / 100;
            irStmt.run(indId, hid, d.id, val, m, `${m}-15`);
          });
        });
      }
    }

    // ========== 预警 ==========
    const alertTitles = [
      { title: '抗菌药物使用强度超标', level: '橙色', indId: 5, msg: '本月抗菌药物使用强度达52.3 DDDs/100床日，超过预警阈值50' },
      { title: '病历甲级率低于目标', level: '黄色', indId: 3, msg: '消化内科病历甲级率88.5%，低于目标值95%' },
      { title: '院内感染率预警', level: '红色', indId: 7, msg: '重症医学科院内感染率5.8%，超过红色阈值5.0%' },
      { title: '平均住院日偏高', level: '黄色', indId: 2, msg: '神经外科平均住院日11.2天，高于目标值8.0天' },
      { title: 'I类切口预防用药率超标', level: '橙色', indId: 6, msg: '骨科I类切口预防用药率55%，超过阈值50%' },
      { title: '手术安全核查未执行', level: '红色', indId: 4, msg: '发现3台手术未完成安全核查，存在严重安全隐患' },
      { title: '药占比偏高', level: '黄色', indId: 15, msg: '本月药占比36.2%，超过阈值35%' },
      { title: '非计划重返手术室', level: '橙色', indId: 9, msg: '普外科发生1例非计划重返手术室事件' },
      { title: '31天再入院率超标', level: '黄色', indId: 10, msg: '心血管内科31天再入院率6.5%，超过阈值6.0%' },
      { title: '患者满意度下降', level: '黄色', indId: 16, msg: '门诊患者满意度降至88.3%，低于目标值95%' },
    ];
    const alertStmt = db.prepare(`INSERT INTO alerts (hospital_id, department_id, indicator_id, level, title, message, status, handler, created_at)
      VALUES (?,?,?,?,?,?,?,?,?)`);
    alertTitles.forEach((a, i) => {
      const hid = 1 + (i % 4);
      const depts = db.prepare('SELECT id FROM departments WHERE hospital_id=?').all(hid) as { id: number }[];
      const deptId = depts[Math.floor(Math.random() * depts.length)].id;
      const status = i < 3 ? '未处理' : i < 7 ? '处理中' : '已关闭';
      const handler = status !== '未处理' ? doctors[Math.floor(Math.random() * doctors.length)] : null;
      const day = String(5 + i * 2).padStart(2, '0');
      alertStmt.run(hid, deptId, a.indId, a.level, a.title, a.msg, status, handler, `2026-07-${day} 10:30:00`);
    });

    // ========== 医务管理功能清单（来源：大理州人民医院新清单.xlsx） ==========
    const modStmt = db.prepare(`INSERT INTO medical_admin_modules (version, module_index, module_name, module_quote, is_required, sort_order) VALUES (?,?,?,?,?,?)`);
    const funcStmt = db.prepare(`INSERT INTO medical_admin_functions (module_id, function_name, sub_function_name, quote, is_yunnan_first, is_required, sort_order) VALUES (?,?,?,?,?,?,?)`);
    let modSort = 0;
    let funcSort = 0;
    for (const mod of medicalAdminData) {
      const result = modStmt.run(mod.version, mod.moduleIndex, mod.moduleName, mod.moduleQuote, mod.isRequired ? 1 : 0, modSort++);
      const moduleId = result.lastInsertRowid as number;
      funcSort = 0;
      for (const func of mod.functions) {
        for (const sub of func.subFunctions) {
          funcStmt.run(moduleId, func.functionName, sub.name, sub.quote || 0, sub.isYunnanFirst ? 1 : 0, sub.isRequired ? 1 : 0, funcSort++);
        }
      }
    }
    console.log('[seed] 医务管理功能清单写入完成');

    // ========== 医务管理模块活动数据 ==========
    const activityStmt = db.prepare(`INSERT INTO medical_admin_activities (module_id, hospital_id, activity_type, title, description, status, priority, responsible_person, department, created_date, due_date, completed_date, metrics) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)`);
    const modules = db.prepare('SELECT id, version, module_index, module_name FROM medical_admin_modules ORDER BY id').all() as any[];
    const activityTemplates: Record<string, any[]> = {
      '医政管理': [
        { type: '授权管理', title: '处方权授权审批', desc: '新入职医师处方权授权申请审批', status: '已完成', priority: '普通', person: '张明远', dept: '医务部', metrics: '本月新增12人,到期提醒3人' },
        { type: '授权管理', title: '手术分级授权', desc: '2026年度手术分级授权周期审核', status: '进行中', priority: '高', person: '李建国', dept: '医务部', metrics: '已审核45人,待审核8人' },
        { type: '排班管理', title: '医疗总值班排班', desc: '8月份医疗总值班排班安排', status: '已完成', priority: '普通', person: '王淑芳', dept: '医务部', metrics: '31天/31班次' },
        { type: '会诊管理', title: 'MDT多学科会诊', desc: '胰腺癌MDT多学科联合诊疗', status: '进行中', priority: '高', person: '刘德海', dept: '肿瘤科', metrics: '参与科室5个,专家7人' },
        { type: '考核管理', title: '医师年度技术评价', desc: '2026年上半年医师个人技术评价', status: '进行中', priority: '普通', person: '陈晓东', dept: '医务部', metrics: '已评价120人,完成率68%' },
        { type: '委员会管理', title: '医疗质量委员会会议', desc: '第三季度医疗质量管理委员会例会', status: '已完成', priority: '普通', person: '赵玉兰', dept: '医务部', metrics: '参会委员15人,议题6项' },
        { type: '档案管理', title: '医师执业档案更新', desc: '全院医师执业档案信息批量更新', status: '已完成', priority: '普通', person: '周志强', dept: '医务部', metrics: '更新186人,完成率100%' },
        { type: '满意度调查', title: '住院患者满意度调查', desc: '7月份住院患者满意度问卷收集与分析', status: '已完成', priority: '普通', person: '吴慧敏', dept: '医务部', metrics: '回收问卷856份,满意度94.2%' },
      ],
      '医疗质量管理': [
        { type: '科级督查', title: '科室自查PDCA', desc: '心血管内科7月份科室自查及PDCA报告', status: '已完成', priority: '普通', person: '张明远', dept: '心血管内科', metrics: '发现问题4项,已整改3项' },
        { type: '院级督查', title: '院级定期质控督查', desc: '第三季度全院医疗质量定期督查', status: '进行中', priority: '高', person: '李建国', dept: '医务部', metrics: '已督查8科室,完成率53%' },
        { type: '专项检查', title: '手术安全专项检查', desc: '手术安全核查制度执行情况专项检查', status: '已完成', priority: '高', person: '王淑芳', dept: '手术室', metrics: '检查手术156台,合格率97.4%' },
        { type: '核心记录本', title: '死亡病例讨论', desc: '7月份死亡病例讨论记录线上登记', status: '已完成', priority: '高', person: '刘德海', dept: '重症医学科', metrics: '讨论病例8例,均已完成记录' },
        { type: '督查分析', title: '督查结果汇总分析', desc: '上半年督查结果汇总与问题分析报告', status: '进行中', priority: '普通', person: '陈晓东', dept: '医务部', metrics: '汇总督查15次,问题32项' },
        { type: '季度查房', title: '院领导季度查房', desc: '第三季度院领导行政查房', status: '已完成', priority: '高', person: '赵玉兰', dept: '院办', metrics: '查房科室6个,反馈问题12项' },
        { type: '专项检查', title: '抗菌药物专项督查', desc: '抗菌药物合理使用专项督查', status: '已完成', priority: '普通', person: '周志强', dept: '药剂科', metrics: '抽查处方420张,不合理18张' },
        { type: '科级督查', title: '总值班查房', desc: '8月第一周医疗总值班查房记录', status: '进行中', priority: '普通', person: '吴慧敏', dept: '医务部', metrics: '查房7次,发现问题5项' },
      ],
      '医疗技术管理': [
        { type: '手术分级', title: '手术分级目录维护', desc: '2026年度手术分级目录更新与维护', status: '已完成', priority: '普通', person: '张明远', dept: '医务部', metrics: '更新术式286项' },
        { type: '新技术管理', title: '新技术新项目立项', desc: '经导管主动脉瓣置换术(TAVR)立项申请', status: '进行中', priority: '高', person: '李建国', dept: '心血管内科', metrics: '委员会审批中,已通过初审' },
        { type: '限制类技术', title: '限制类技术备案', desc: '三级内镜技术临床应用备案更新', status: '已完成', priority: '普通', person: '王淑芳', dept: '消化内科', metrics: '备案技术5项,授权医师12人' },
        { type: '新技术管理', title: '新技术阶段性考察', desc: '机器人辅助手术系统阶段性评估', status: '进行中', priority: '普通', person: '刘德海', dept: '手术室', metrics: '已完成手术86台,成功率98.8%' },
        { type: '中医技术', title: '中医医疗技术应用评价', desc: '针灸推拿科中医技术应用效果评价', status: '已完成', priority: '普通', person: '陈晓东', dept: '中医科', metrics: '评价技术8项,优良率92%' },
        { type: '限制类技术', title: '造血干细胞移植技术', desc: '限制类医疗技术临床应用数据上报', status: '进行中', priority: '高', person: '赵玉兰', dept: '血液科', metrics: '本季度实施12例,数据已上报' },
      ],
      '培训考试管理': [
        { type: '课程管理', title: '医疗核心制度培训', desc: '18项医疗核心制度在线培训课程', status: '已完成', priority: '普通', person: '张明远', dept: '教务部', metrics: '学习人数286人,完成率96.5%' },
        { type: '考试管理', title: '三基理论考试', desc: '2026年第三季度三基理论在线考试', status: '进行中', priority: '高', person: '李建国', dept: '教务部', metrics: '参考人数268人,及格率94.8%' },
        { type: '课程管理', title: '手术安全规范课程', desc: '手术安全核查规范操作培训', status: '进行中', priority: '普通', person: '王淑芳', dept: '手术室', metrics: '已上传课件,学习人数56人' },
        { type: '考试管理', title: '抗菌药物知识考试', desc: '抗菌药物分级管理知识考试', status: '已完成', priority: '普通', person: '刘德海', dept: '药剂科', metrics: '参考人数145人,平均分88.6' },
        { type: '知识库', title: '临床指南知识库更新', desc: '2026版临床诊疗指南知识库更新', status: '已完成', priority: '普通', person: '陈晓东', dept: '教务部', metrics: '更新指南42篇,下载356次' },
        { type: '考试管理', title: '住培医师结业考核', desc: '2026年度住院医师规范化培训结业考核', status: '进行中', priority: '高', person: '赵玉兰', dept: '教务部', metrics: '参考28人,理论+技能考核' },
      ],
      '医务管理移动端': [
        { type: '移动审批', title: '处方权移动审批', desc: '新入职医师处方权移动端审批', status: '已完成', priority: '普通', person: '张明远', dept: '医务部', metrics: '移动审批8件,平均耗时2.5小时' },
        { type: '移动督查', title: '院级移动督查', desc: '移动端院级质控现场督查', status: '进行中', priority: '普通', person: '李建国', dept: '医务部', metrics: '已督查3科室,拍照取证12张' },
        { type: '排班查看', title: '值班排班移动查看', desc: '医疗总值班排班移动端实时查看', status: '已完成', priority: '普通', person: '王淑芳', dept: '医务部', metrics: '日活跃用户45人' },
        { type: '移动审批', title: '会诊申请移动审批', desc: '院内大会诊移动端申请与审批', status: '进行中', priority: '高', person: '刘德海', dept: '心血管内科', metrics: '待审批2件,已审批5件' },
      ],
      '智能简报': [
        { type: '简报生成', title: '月度医疗工作简报', desc: '2026年7月医疗工作简报自动生成', status: '已完成', priority: '高', person: '系统自动', dept: '医务部', metrics: '数据源12个,生成报告28页' },
        { type: '数据采集', title: 'HIS数据自动采集', desc: 'HIS系统医疗数据自动采集与校验', status: '进行中', priority: '普通', person: '系统自动', dept: '信息科', metrics: '采集数据15680条,校验通过率99.2%' },
        { type: '简报生成', title: '季度质控分析简报', desc: '第三季度医疗质量分析简报', status: '进行中', priority: '高', person: '系统自动', dept: '医务部', metrics: '模板已配置,数据采集中' },
        { type: '模板配置', title: '简报模板更新', desc: '医疗工作简报模板配置更新', status: '已完成', priority: '普通', person: '陈晓东', dept: '医务部', metrics: '更新模板3套,新增图表8个' },
      ],
      '不良事件管理': [
        { type: '事件上报', title: '药品不良反应事件', desc: '患者输注头孢类药物后出现过敏性休克', status: '已整改', priority: '高', person: '张明远', dept: '药剂科', metrics: '上报及时,已RCA分析' },
        { type: '事件上报', title: '院内跌倒事件', desc: '老年患者病房内跌倒,造成软组织挫伤', status: '分析中', priority: '高', person: '李建国', dept: '骨科', metrics: '等级II级,已上报医务部' },
        { type: 'RCA分析', title: '导管相关感染RCA', desc: '导管相关血流感染根因分析', status: '进行中', priority: '高', person: '王淑芳', dept: 'ICU', metrics: '已完成鱼骨图,待真因标注' },
        { type: '事件整改', title: '用药错误事件整改', desc: '相似药品混用事件整改追踪', status: '已整改', priority: '普通', person: '刘德海', dept: '药剂科', metrics: '整改措施5项,PDCA已完成' },
        { type: '事件上报', title: '输血不良反应', desc: '输注红细胞悬液后出现发热反应', status: '已整改', priority: '普通', person: '陈晓东', dept: '输血科', metrics: '等级I级,已完成上报' },
        { type: '统计分析', title: '月度不良事件统计', desc: '7月份不良事件汇总统计分析', status: '已完成', priority: '普通', person: '赵玉兰', dept: '医务部', metrics: '上报事件23件,已分析18件' },
        { type: '事件分享', title: '典型事件安全分享', desc: '药物混淆事件全院脱敏分享', status: '已完成', priority: '普通', person: '周志强', dept: '医务部', metrics: '分享科室15个,学习人数286人' },
        { type: '事件上报', title: '手术器械遗留', desc: '手术中纱布清点不符,延迟关腔', status: '分析中', priority: '高', person: '吴慧敏', dept: '手术室', metrics: '等级III级,已启动RCA' },
      ],
      '医疗纠纷管理': [
        { type: '投诉登记', title: '门诊投诉登记', desc: '患者投诉门诊候诊时间过长', status: '已处理', priority: '普通', person: '张明远', dept: '门诊办', metrics: '已沟通解释,满意度恢复' },
        { type: '纠纷案件', title: '术后并发症纠纷', desc: '患者术后出现吻合口瘘引发纠纷', status: '调解中', priority: '高', person: '李建国', dept: '普外科', metrics: '已转入医调委调解' },
        { type: '院内调查', title: '诊疗争议院内调查', desc: '心血管内科诊疗方案争议调查', status: '进行中', priority: '高', person: '王淑芳', dept: '心血管内科', metrics: '多科室协同调查中' },
        { type: '医调委管理', title: '医调委调解案件', desc: '骨折内固定失败案件医调委调解', status: '调解中', priority: '高', person: '刘德海', dept: '骨科', metrics: '调解进行中,预估赔付8万' },
        { type: '司法诉讼', title: '医疗损害诉讼', desc: '患者诉神经外科医疗损害赔偿', status: '诉讼中', priority: '高', person: '陈晓东', dept: '神经外科', metrics: '已开庭审理,等待判决' },
        { type: '赔付管理', title: '纠纷赔付审批', desc: '门诊误诊纠纷赔付金额审批', status: '已完成', priority: '普通', person: '赵玉兰', dept: '财务部', metrics: '赔付金额3.5万,已结案' },
        { type: '原因分析', title: '纠纷原因分析报告', desc: '上半年医疗纠纷原因统计分析', status: '已完成', priority: '普通', person: '周志强', dept: '医务部', metrics: '分析案件12件,主要原因沟通不足' },
        { type: '整改管理', title: '科室整改追踪', desc: '急诊科纠纷整改措施追踪', status: '进行中', priority: '普通', person: '吴慧敏', dept: '急诊科', metrics: '整改措施6项,已完成4项' },
      ],
      '医疗风险管理': [
        { type: '风险预警', title: '高龄患者风险预警', desc: '85岁高龄术后患者自动预警', status: '已干预', priority: '高', person: '张明远', dept: '骨科', metrics: '风险评分82分,已通知科主任' },
        { type: '风险干预', title: '危重患者干预处理', desc: '重症患者多器官功能衰竭风险干预', status: '进行中', priority: '高', person: '李建国', dept: 'ICU', metrics: '干预方案已启动,持续监测' },
        { type: '风险预警', title: '非计划重返手术风险', desc: '术后出血风险患者自动预警', status: '已干预', priority: '高', person: '王淑芳', dept: '普外科', metrics: '风险评分76分,已手术探查' },
        { type: '患者画像', title: '风险患者360画像', desc: '高危患者综合风险评估与画像生成', status: '已完成', priority: '普通', person: '系统自动', dept: '医务部', metrics: '已生成画像56份' },
        { type: '风险分析', title: '科室风险月度分析', desc: '各科室7月份医疗风险统计分析', status: '已完成', priority: '普通', person: '刘德海', dept: '医务部', metrics: '分析科室15个,高风险患者12人' },
        { type: '风险预警', title: '院内感染风险预警', desc: '多重耐药菌感染风险自动预警', status: '已干预', priority: '高', person: '陈晓东', dept: '院感科', metrics: '预警3例,已启动隔离措施' },
        { type: 'AI学习', title: 'AI风险模型优化', desc: '风险预警模型自主学习与参数优化', status: '进行中', priority: '普通', person: '系统自动', dept: '信息科', metrics: '本月优化参数8个,准确率提升2.3%' },
        { type: '风险干预', title: '用药风险干预', desc: '高危药品联合使用风险干预', status: '已完成', priority: '普通', person: '赵玉兰', dept: '药剂科', metrics: '干预处方5张,均已调整' },
      ],
    };

    for (const mod of modules) {
      const templates = activityTemplates[mod.module_name] || [];
      templates.forEach((t, i) => {
        const createdMonth = String(1 + Math.floor(Math.random() * 7)).padStart(2, '0');
        const createdDay = String(1 + Math.floor(Math.random() * 28)).padStart(2, '0');
        const dueDate = t.status === '已完成' || t.status === '已整改' || t.status === '已干预' ? null : `2026-08-${15 + i}`;
        const completedDate = t.status === '已完成' || t.status === '已整改' || t.status === '已干预' ? `2026-${createdMonth}-${createdDay}` : null;
        activityStmt.run(mod.id, 1, t.type, t.title, t.desc, t.status, t.priority, t.person, t.dept, `2026-${createdMonth}-${createdDay}`, dueDate, completedDate, t.metrics);
      });
    }
    console.log('[seed] 医务管理模块活动数据写入完成');

    // ========== 医院等级评审数据 ==========
    const chapStmt = db.prepare('INSERT INTO accreditation_chapters (part, chapter_number, chapter_name, description, sort_order) VALUES (?,?,?,?,?)');
    const sectStmt = db.prepare('INSERT INTO accreditation_sections (chapter_id, section_number, section_name, description, item_count, sort_order) VALUES (?,?,?,?,?,?)');
    const accredIndStmt = db.prepare('INSERT INTO accreditation_indicators (section_id, indicator_code, indicator_name, category, requirement, target_value, unit, is_key, sort_order) VALUES (?,?,?,?,?,?,?,?,?)');
    const scoreStmt = db.prepare('INSERT INTO accreditation_scores (hospital_id, indicator_id, score, max_score, compliance_rate, status, evaluator, eval_date, evidence, issues) VALUES (?,?,?,?,?,?,?,?,?,?)');

    const evaluators = ['张明远', '李建国', '王淑芳', '刘德海', '陈晓东', '赵玉兰', '周志强', '吴慧敏'];
    const evalStatuses = [
      { status: '符合', rateRange: [90, 100], weight: 0.6 },
      { status: '基本符合', rateRange: [70, 89], weight: 0.25 },
      { status: '不符合', rateRange: [0, 69], weight: 0.1 },
      { status: '不适用', rateRange: [100, 100], weight: 0.05 },
    ];

    let chapSort = 0;
    for (const chap of accreditationData) {
      const chapResult = chapStmt.run(chap.part, chap.chapterNumber, chap.chapterName, chap.description, chapSort++);
      const chapterId = chapResult.lastInsertRowid as number;
      let sectSort = 0;
      for (const sect of chap.sections) {
        const sectResult = sectStmt.run(chapterId, sect.sectionNumber, sect.sectionName, sect.description, sect.indicators.length, sectSort++);
        const sectionId = sectResult.lastInsertRowid as number;
        let indSort = 0;
        for (const ind of sect.indicators) {
          const indResult = accredIndStmt.run(sectionId, ind.code, ind.name, ind.category, ind.requirement, ind.targetValue, ind.unit, ind.isKey ? 1 : 0, indSort++);
          const indicatorId = indResult.lastInsertRowid as number;

          // 为4家医院各生成评审评分
          for (let hid = 1; hid <= 4; hid++) {
            const rand = Math.random();
            let cumWeight = 0;
            let selected = evalStatuses[0];
            for (const es of evalStatuses) {
              cumWeight += es.weight;
              if (rand <= cumWeight) { selected = es; break; }
            }
            let rate: number;
            if (selected.status === '不适用') {
              rate = 100;
            } else {
              rate = Math.round(selected.rateRange[0] + Math.random() * (selected.rateRange[1] - selected.rateRange[0]));
            }
            const score = Math.round(rate * 100) / 100;
            const evaluator = evaluators[Math.floor(Math.random() * evaluators.length)];
            const evalDate = `2026-0${1 + Math.floor(Math.random() * 7)}-${10 + Math.floor(Math.random() * 18)}`;
            const evidence = selected.status === '符合' ? '相关制度完善，执行记录完整，现场核查确认达标' :
              selected.status === '基本符合' ? '基本制度已建立，部分执行记录需完善' :
              selected.status === '不适用' ? '本院未开展相关业务，不适用' : '制度缺失或执行不到位，需限期整改';
            const issues = selected.status === '不符合' ? '存在明显缺陷，需立即整改并复查' : selected.status === '基本符合' ? '部分环节待改进' : null;
            scoreStmt.run(hid, indicatorId, score, 100, rate, selected.status, evaluator, evalDate, evidence, issues);
          }
        }
      }
    }
    console.log('[seed] 医院等级评审数据写入完成');

    // ========== DRG医保支付数据 ==========
    const drgGroups = [
      { group: 'AH1', name: '胰胆恶性肿瘤', weight: 2.85, stdCost: 28000 },
      { group: 'BB1', name: '脑缺血性疾病', weight: 1.42, stdCost: 12000 },
      { group: 'CB1', name: '眼部手术', weight: 0.78, stdCost: 6500 },
      { group: 'DJ1', name: '头颈恶性肿瘤', weight: 2.15, stdCost: 18500 },
      { group: 'EJ1', name: '呼吸系统感染', weight: 1.05, stdCost: 9500 },
      { group: 'FD1', name: '冠状动脉介入治疗', weight: 2.45, stdCost: 22000 },
      { group: 'GC1', name: '消化系统恶性肿瘤', weight: 2.62, stdCost: 24500 },
      { group: 'HC1', name: '肝胆手术', weight: 2.18, stdCost: 19500 },
      { group: 'IC1', name: '肌肉骨骼手术', weight: 1.88, stdCost: 16000 },
      { group: 'JC1', name: '乳腺手术', weight: 1.35, stdCost: 11000 },
      { group: 'KD1', name: '肾透析', weight: 1.52, stdCost: 13000 },
      { group: 'LC1', name: '剖宫产', weight: 0.65, stdCost: 5800 },
    ];
    const drgStmt = db.prepare(`INSERT INTO drg_cases (hospital_id, department_id, drg_group, drg_name, case_count, avg_cost, standard_cost, deviation_rate, cmi, weight, low_risk_death, record_month) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`);
    for (let hid = 1; hid <= 4; hid++) {
      const depts = db.prepare('SELECT id FROM departments WHERE hospital_id=?').all(hid) as { id: number }[];
      for (let month = 1; month <= 7; month++) {
        const sampleDepts = depts.sort(() => Math.random() - 0.5).slice(0, Math.min(6, depts.length));
        sampleDepts.forEach(d => {
          const drg = drgGroups[Math.floor(Math.random() * drgGroups.length)];
          const caseCount = 5 + Math.floor(Math.random() * 30);
          const avgCost = Math.round(drg.stdCost * (0.8 + Math.random() * 0.4));
          const deviation = Math.round((avgCost - drg.stdCost) / drg.stdCost * 1000) / 10;
          const cmi = Math.round((0.8 + Math.random() * 1.2) * 100) / 100;
          const lowRiskDeath = Math.random() > 0.95 ? 1 : 0;
          drgStmt.run(hid, d.id, drg.group, drg.name, caseCount, avgCost, drg.stdCost, deviation, cmi, drg.weight, lowRiskDeath, `2026-${String(month).padStart(2,'0')}`);
        });
      }
    }

    // ========== 病案首页质控数据 ==========
    const homepageDefects = ['主诊断编码错误', '其他诊断遗漏', '手术操作编码不规范', '出院日期逻辑错误', '性别与诊断不一致', '新生儿体重缺失', '麻醉方式未填', '切口愈合等级未填', '过敏药物未记录', '血型未填'];
    const hpqcStmt = db.prepare(`INSERT INTO homepage_qc_records (hospital_id, department_id, patient_name, record_id, score, defect_count, defects, qc_type, checker, check_date, status) VALUES (?,?,?,?,?,?,?,?,?,?,?)`);
    const qcTypes = ['入院首页', '出院首页', '转科首页', '手术首页'];
    for (let hid = 1; hid <= 4; hid++) {
      const depts = db.prepare('SELECT id FROM departments WHERE hospital_id=?').all(hid) as { id: number }[];
      depts.forEach(d => {
        for (let i = 0; i < 15; i++) {
          const score = 70 + Math.random() * 30;
          const defectCount = score < 85 ? 1 + Math.floor(Math.random() * 5) : Math.random() > 0.5 ? 1 : 0;
          const defects = defectCount > 0 ? homepageDefects.sort(() => Math.random() - 0.5).slice(0, defectCount).join('；') : null;
          const status = score >= 90 ? '甲级' : score >= 80 ? '乙级' : '丙级';
          const month = String(1 + Math.floor(Math.random() * 7)).padStart(2, '0');
          const day = String(1 + Math.floor(Math.random() * 28)).padStart(2, '0');
          hpqcStmt.run(hid, d.id, patients[Math.floor(Math.random() * patients.length)], `BL${2026}${String(Math.floor(Math.random()*9999)).padStart(4,'0')}`, Math.round(score*10)/10, defectCount, defects, qcTypes[Math.floor(Math.random()*qcTypes.length)], doctors[Math.floor(Math.random()*doctors.length)], `2026-${month}-${day}`, status);
        }
      });
    }

    // ========== 病历内涵质控数据 ==========
    const recordDefects = ['诊断依据不充分', '鉴别诊断分析不足', '治疗方案合理性存疑', '病程记录不及时', '知情告知不充分', '病情分析逻辑混乱', '用药调整无依据', '辅助检查解读不当'];
    const recTypes = ['入院记录', '首次病程', '日常病程', '上级查房记录', '出院小结', '抢救记录'];
    const rqcStmt = db.prepare(`INSERT INTO record_qc_tasks (hospital_id, department_id, patient_name, record_type, qc_type, score, diagnosis_logic, treatment_rationality, record_timeliness, logic_consistency, defect_count, defects, qc_person, qc_date, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`);
    const rqcTypes = ['常规质控', '专项质控', '重点质控', '随机抽查'];
    for (let hid = 1; hid <= 4; hid++) {
      const depts = db.prepare('SELECT id FROM departments WHERE hospital_id=?').all(hid) as { id: number }[];
      depts.forEach(d => {
        for (let i = 0; i < 12; i++) {
          const diagLogic = 75 + Math.random() * 25;
          const treatRational = 78 + Math.random() * 22;
          const recordTimeliness = 80 + Math.random() * 20;
          const logicConsistency = 82 + Math.random() * 18;
          const overallScore = (diagLogic + treatRational + recordTimeliness + logicConsistency) / 4;
          const defectCount = overallScore < 85 ? 1 + Math.floor(Math.random() * 4) : Math.random() > 0.6 ? 1 : 0;
          const defects = defectCount > 0 ? recordDefects.sort(() => Math.random() - 0.5).slice(0, defectCount).join('；') : null;
          const status = overallScore >= 90 ? '优秀' : overallScore >= 80 ? '合格' : '需整改';
          const month = String(1 + Math.floor(Math.random() * 7)).padStart(2, '0');
          const day = String(1 + Math.floor(Math.random() * 28)).padStart(2, '0');
          rqcStmt.run(hid, d.id, patients[Math.floor(Math.random()*patients.length)], recTypes[Math.floor(Math.random()*recTypes.length)], rqcTypes[Math.floor(Math.random()*rqcTypes.length)], Math.round(overallScore*10)/10, Math.round(diagLogic*10)/10, Math.round(treatRational*10)/10, Math.round(recordTimeliness*10)/10, Math.round(logicConsistency*10)/10, defectCount, defects, doctors[Math.floor(Math.random()*doctors.length)], `2026-${month}-${day}`, status);
        }
      });
    }
    console.log('[seed] DRG/首页质控/内涵质控数据写入完成');

    // ========== 三级公立医院绩效考核数据 ==========
    const phIndicators = [
      // 医疗质量 (10项, 4项国家监测)
      { dim: '医疗质量', code: 'D-01', name: '出院患者手术占比', unit: '%', target: '≥30', dir: '越高越好', monitor: false, weight: 1 },
      { dim: '医疗质量', code: 'D-02', name: '出院患者微创手术占比', unit: '%', target: '≥15', dir: '越高越好', monitor: false, weight: 1 },
      { dim: '医疗质量', code: 'D-03', name: '出院患者三级手术占比', unit: '%', target: '≥25', dir: '越高越好', monitor: false, weight: 1 },
      { dim: '医疗质量', code: 'D-04', name: '出院患者四级手术占比', unit: '%', target: '≥10', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '医疗质量', code: 'D-05', name: '手术患者并发症发生率', unit: '%', target: '≤2', dir: '越低越好', monitor: false, weight: 1 },
      { dim: '医疗质量', code: 'D-06', name: 'I类切口手术部位感染率', unit: '%', target: '≤0.5', dir: '越低越好', monitor: false, weight: 1 },
      { dim: '医疗质量', code: 'D-07', name: 'DRG-CMI值', unit: '值', target: '≥1.0', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '医疗质量', code: 'D-08', name: 'DRG组数', unit: '组', target: '≥600', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '医疗质量', code: 'D-09', name: '低风险组死亡率', unit: '%', target: '≤0.1', dir: '越低越好', monitor: true, weight: 2 },
      { dim: '医疗质量', code: 'D-10', name: '外科手术前关节脱位发生率', unit: '%', target: '≤0.5', dir: '越低越好', monitor: false, weight: 1 },

      // 运营效率 (9项, 5项国家监测)
      { dim: '运营效率', code: 'E-01', name: '门诊收入占比', unit: '%', target: '≥35', dir: '越高越好', monitor: false, weight: 1 },
      { dim: '运营效率', code: 'E-02', name: '门诊收入中来自医保基金比例', unit: '%', target: '≥40', dir: '越高越好', monitor: false, weight: 1 },
      { dim: '运营效率', code: 'E-03', name: '住院收入中来自医保基金比例', unit: '%', target: '≥50', dir: '越高越好', monitor: false, weight: 1 },
      { dim: '运营效率', code: 'E-04', name: '医疗服务收入（不含药品、耗材、检查检验收入）占医疗收入比例', unit: '%', target: '≥35', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '运营效率', code: 'E-05', name: '人员支出占业务支出比重', unit: '%', target: '≥35', dir: '适中', monitor: true, weight: 2 },
      { dim: '运营效率', code: 'E-06', name: '万元收入耗材支出', unit: '元', target: '≤250', dir: '越低越好', monitor: true, weight: 2 },
      { dim: '运营效率', code: 'E-07', name: '床位使用率', unit: '%', target: '93', dir: '适中', monitor: true, weight: 2 },
      { dim: '运营效率', code: 'E-08', name: '出院患者平均住院日', unit: '天', target: '≤9', dir: '越低越好', monitor: false, weight: 1 },
      { dim: '运营效率', code: 'E-09', name: '每名执业医师日均担负诊疗人次', unit: '人次', target: '≤10', dir: '适中', monitor: false, weight: 1 },

      // 持续发展 (8项, 4项国家监测)
      { dim: '持续发展', code: 'F-01', name: '专科能力（CMI）', unit: '值', target: '≥1.0', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '持续发展', code: 'F-02', name: '手术患者术后住院期间死亡率', unit: '%', target: '≤0.5', dir: '越低越好', monitor: false, weight: 1 },
      { dim: '持续发展', code: 'F-03', name: '医院住院医师首次参加医师资格考试通过率', unit: '%', target: '≥80', dir: '越高越好', monitor: false, weight: 1 },
      { dim: '持续发展', code: 'F-04', name: '医院承担培养医学人才工作成效', unit: '分', target: '≥80', dir: '越高越好', monitor: false, weight: 1 },
      { dim: '持续发展', code: 'F-05', name: '每百名卫生技术人员科研项目经费', unit: '万元', target: '≥100', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '持续发展', code: 'F-06', name: '每百名卫生技术人员科研成果转化金额', unit: '万元', target: '≥10', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '持续发展', code: 'F-07', name: '公共财政支出占总支出比例', unit: '%', target: '≥15', dir: '越高越好', monitor: false, weight: 1 },
      { dim: '持续发展', code: 'F-08', name: '医务人员中高级职称占比', unit: '%', target: '≥40', dir: '越高越好', monitor: false, weight: 1 },

      // 满意度评价 (3项, 3项国家监测)
      { dim: '满意度评价', code: 'G-01', name: '门诊患者满意度', unit: '%', target: '≥90', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '满意度评价', code: 'G-02', name: '住院患者满意度', unit: '%', target: '≥92', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '满意度评价', code: 'G-03', name: '医务人员满意度', unit: '%', target: '≥85', dir: '越高越好', monitor: true, weight: 2 },

      // 国家监测附加指标
      { dim: '国家监测', code: 'N-01', name: '合理用药（抗菌药物使用强度DDDs）', unit: 'DDDs', target: '≤40', dir: '越低越好', monitor: true, weight: 2 },
      { dim: '国家监测', code: 'N-02', name: '电子病历应用功能水平分级', unit: '级', target: '≥4', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '国家监测', code: 'N-03', name: '重点监控高值医用耗材收入占比', unit: '%', target: '≤10', dir: '越低越好', monitor: true, weight: 2 },
      { dim: '国家监测', code: 'N-04', name: '重点专业质量控制指标覆盖率', unit: '%', target: '≥90', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '国家监测', code: 'N-05', name: '单病种质量控制指标覆盖率', unit: '%', target: '≥80', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '国家监测', code: 'N-06', name: '大型医用设备检查阳性率', unit: '%', target: '≥70', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '国家监测', code: 'N-07', name: '优质护理服务病房覆盖率', unit: '%', target: '100', dir: '越高越好', monitor: true, weight: 2 },
      { dim: '国家监测', code: 'N-08', name: '日间手术占择期手术比例', unit: '%', target: '≥10', dir: '越高越好', monitor: true, weight: 2 },
    ];

    const phIndStmt = db.prepare('INSERT INTO ph_assessment_indicators (dimension, indicator_code, indicator_name, unit, target_value, direction, is_national_monitor, weight, sort_order) VALUES (?,?,?,?,?,?,?,?,?)');
    const phScoreStmt = db.prepare('INSERT INTO ph_assessment_scores (hospital_id, indicator_id, current_value, score, max_score, national_avg, province_avg, rank_national, rank_province, trend, status, eval_period, data_source, remark) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)');

    phIndicators.forEach((ind, idx) => {
      const result = phIndStmt.run(ind.dim, ind.code, ind.name, ind.unit, ind.target, ind.dir, ind.monitor ? 1 : 0, ind.weight, idx);
      const indicatorId = result.lastInsertRowid as number;

      // 为4家医院生成考核成绩
      for (let hid = 1; hid <= 4; hid++) {
        // 三甲医院成绩更好
        const baseLevel = hid === 1 ? 0.88 : hid === 2 ? 0.82 : hid === 3 ? 0.72 : 0.68;
        const variance = (Math.random() - 0.5) * 0.15;
        const performance = Math.max(0.45, Math.min(0.98, baseLevel + variance));
        const score = Math.round(performance * 100 * 10) / 10;

        // 生成当前值
        let currentValue: number;
        const targetNum = parseFloat(ind.target.replace(/[≥≤><]/g, ''));
        if (!isNaN(targetNum)) {
          if (ind.dir === '越高越好') {
            currentValue = Math.round(targetNum * performance * 10) / 10;
          } else if (ind.dir === '越低越好') {
            currentValue = Math.round(targetNum * (2 - performance) * 10) / 10;
          } else {
            currentValue = Math.round(targetNum * (0.9 + Math.random() * 0.2) * 10) / 10;
          }
        } else {
          currentValue = Math.round((50 + Math.random() * 45) * 10) / 10;
        }

        const nationalAvg = Math.round(currentValue * (0.85 + Math.random() * 0.2) * 10) / 10;
        const provinceAvg = Math.round(currentValue * (0.88 + Math.random() * 0.15) * 10) / 10;
        const rankNational = Math.floor(200 + Math.random() * 1800);
        const rankProvince = Math.floor(10 + Math.random() * 80);

        const trends = ['上升', '上升', '持平', '下降'];
        const trend = trends[Math.floor(Math.random() * trends.length)];

        const status = score >= 90 ? '优秀' : score >= 75 ? '达标' : score >= 60 ? '待改进' : '不达标';
        const dataSources = ['国家卫健委直报系统', '省卫健委质控平台', 'HIS系统提取', 'DRG分组器', '病案首页系统'];
        const dataSource = dataSources[Math.floor(Math.random() * dataSources.length)];
        const remarks = ['指标持续改善', '排名稳步提升', '需关注趋势变化', '已达目标值', '接近全国平均水平', '高于省级平均'];
        const remark = remarks[Math.floor(Math.random() * remarks.length)];

        phScoreStmt.run(hid, indicatorId, currentValue, score, 100, nationalAvg, provinceAvg, rankNational, rankProvince, trend, status, '2026年上半年', dataSource, remark);
      }
    });
    console.log('[seed] 三级公立医院绩效考核数据写入完成');
  });

  insert();
  console.log('[seed] 种子数据写入完成');
}
