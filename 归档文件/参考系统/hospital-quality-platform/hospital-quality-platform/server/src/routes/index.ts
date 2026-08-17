import { Router } from 'express';
import { db } from '../db.js';

const router = Router();

// ========== 医院列表 ==========
router.get('/hospitals', (_req, res) => {
  const rows = db.prepare('SELECT * FROM hospitals ORDER BY id').all();
  res.json(rows);
});

// ========== 仪表盘概览 ==========
router.get('/dashboard/overview', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;

  const hospital = db.prepare('SELECT * FROM hospitals WHERE id=?').get(hospitalId) as any;

  // 核心制度执行情况
  const coreStats = db.prepare(`
    SELECT status, COUNT(*) as count, AVG(completion_rate) as avg_rate
    FROM core_system_executions WHERE hospital_id=?
    GROUP BY status
  `).all(hospitalId);

  // 病历质量
  const recordStats = db.prepare(`
    SELECT status, COUNT(*) as count, AVG(score) as avg_score
    FROM medical_records WHERE hospital_id=?
    GROUP BY status
  `).all(hospitalId);

  // 手术安全核查
  const surgeryStats = db.prepare(`
    SELECT
      COUNT(*) as total,
      SUM(CASE WHEN safety_checklist=1 THEN 1 ELSE 0 END) as checked,
      SUM(CASE WHEN complications IS NOT NULL THEN 1 ELSE 0 END) as complications
    FROM surgeries WHERE hospital_id=?
  `).get(hospitalId) as any;

  // 预警统计
  const alertStats = db.prepare(`
    SELECT level, COUNT(*) as count
    FROM alerts WHERE hospital_id=? AND status!='已关闭'
    GROUP BY level
  `).all(hospitalId);

  // 不良事件/用药
  const drugStats = db.prepare(`
    SELECT
      SUM(unreasonable_count) as unreasonable,
      SUM(audit_count) as audited
    FROM drug_usages WHERE hospital_id=?
  `).get(hospitalId) as any;

  // 指标达标情况
  const indicatorCompliance = db.prepare(`
    SELECT COUNT(DISTINCT ir.indicator_id) as total,
      SUM(CASE WHEN ir.value <= i.target_value AND i.direction='越低越好' THEN 1
               WHEN ir.value >= i.target_value AND i.direction='越高越好' THEN 1
               WHEN i.direction='适中' AND ABS(ir.value - i.target_value) < ABS(i.warning_threshold - i.target_value) THEN 1
               ELSE 0 END) as compliant
    FROM indicator_records ir
    JOIN indicators i ON ir.indicator_id = i.id
    WHERE ir.hospital_id=? AND ir.department_id IS NULL
      AND ir.period = (SELECT MAX(period) FROM indicator_records WHERE hospital_id=? AND department_id IS NULL)
  `).get(hospitalId, hospitalId) as any;

  res.json({
    hospital,
    coreSystems: coreStats,
    records: recordStats,
    surgeries: surgeryStats,
    alerts: alertStats,
    drugs: drugStats,
    indicators: { total: indicatorCompliance?.total || 0, compliant: indicatorCompliance?.compliant || 0 },
  });
});

// ========== 指标趋势 ==========
router.get('/indicators/trends', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const rows = db.prepare(`
    SELECT i.id, i.name, i.unit, i.target_value, i.warning_threshold, i.direction, i.category,
           ir.period, ir.value
    FROM indicator_records ir
    JOIN indicators i ON ir.indicator_id = i.id
    WHERE ir.hospital_id=? AND ir.department_id IS NULL
    ORDER BY i.category, i.id, ir.period
  `).all(hospitalId);

  // 按指标分组
  const grouped: Record<number, any> = {};
  rows.forEach((r: any) => {
    if (!grouped[r.id]) {
      grouped[r.id] = {
        id: r.id, name: r.name, unit: r.unit, target: r.target_value,
        threshold: r.warning_threshold, direction: r.direction, category: r.category,
        data: [],
      };
    }
    grouped[r.id].data.push({ period: r.period, value: r.value });
  });

  res.json(Object.values(grouped));
});

// ========== 科室对比 ==========
router.get('/indicators/department-comparison', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const indicatorId = req.query.indicatorId || 3;

  const indicator = db.prepare('SELECT * FROM indicators WHERE id=?').get(indicatorId) as any;

  const rows = db.prepare(`
    SELECT d.id, d.name as dept_name, d.category as dept_category,
           ir.value, ir.period
    FROM indicator_records ir
    JOIN departments d ON ir.department_id = d.id
    WHERE ir.hospital_id=? AND ir.indicator_id=?
    ORDER BY d.id, ir.period
  `).all(hospitalId, indicatorId);

  const grouped: Record<number, any> = {};
  rows.forEach((r: any) => {
    if (!grouped[r.id]) {
      grouped[r.id] = { deptId: r.id, deptName: r.dept_name, deptCategory: r.dept_category, data: [] };
    }
    grouped[r.id].data.push({ period: r.period, value: r.value });
  });

  res.json({ indicator, departments: Object.values(grouped) });
});

// ========== 指标列表 ==========
router.get('/indicators', (_req, res) => {
  const rows = db.prepare('SELECT * FROM indicators ORDER BY category, id').all();
  res.json(rows);
});

// ========== 指标最新值 ==========
router.get('/indicators/latest', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const rows = db.prepare(`
    SELECT i.*, ir.value, ir.period,
      CASE WHEN i.direction='越低越好' AND ir.value <= i.target_value THEN '达标'
           WHEN i.direction='越高越好' AND ir.value >= i.target_value THEN '达标'
           WHEN i.direction='适中' AND ABS(ir.value - i.target_value) < ABS(i.warning_threshold - i.target_value) THEN '达标'
           WHEN i.direction='越低越好' AND ir.value > i.warning_threshold THEN '红色预警'
           WHEN i.direction='越高越好' AND ir.value < i.warning_threshold THEN '红色预警'
           ELSE '黄色预警' END as compliance
    FROM indicators i
    JOIN indicator_records ir ON ir.indicator_id = i.id
    WHERE ir.hospital_id=? AND ir.department_id IS NULL
      AND ir.period = (SELECT MAX(period) FROM indicator_records WHERE hospital_id=? AND department_id IS NULL AND indicator_id=i.id)
    ORDER BY i.category, i.id
  `).all(hospitalId, hospitalId);
  res.json(rows);
});

// ========== 核心制度 ==========
router.get('/core-systems', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const rows = db.prepare(`
    SELECT cs.*, cse.status, cse.completion_rate, cse.responsible_person,
           cse.last_check_date, cse.issues, cse.id as exec_id,
           d.name as dept_name
    FROM core_systems cs
    LEFT JOIN core_system_executions cse ON cse.system_id = cs.id AND cse.hospital_id=?
    LEFT JOIN departments d ON cse.department_id = d.id
    ORDER BY cs.category, cs.id
  `).all(hospitalId);

  // 按制度分组
  const grouped: Record<number, any> = {};
  rows.forEach((r: any) => {
    if (!grouped[r.id]) {
      grouped[r.id] = {
        id: r.id, name: r.name, category: r.category,
        description: r.description, requirement: r.requirement,
        executions: [],
      };
    }
    if (r.exec_id) {
      grouped[r.id].executions.push({
        execId: r.exec_id, status: r.status, completionRate: r.completion_rate,
        responsiblePerson: r.responsible_person, lastCheckDate: r.last_check_date,
        issues: r.issues, deptName: r.dept_name,
      });
    }
  });

  res.json(Object.values(grouped));
});

router.get('/core-systems/stats', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const rows = db.prepare(`
    SELECT cs.category,
      COUNT(cse.id) as total,
      SUM(CASE WHEN cse.status='执行中' THEN 1 ELSE 0 END) as executing,
      SUM(CASE WHEN cse.status='待落实' THEN 1 ELSE 0 END) as pending,
      SUM(CASE WHEN cse.status='不合规' THEN 1 ELSE 0 END) as noncompliant,
      AVG(cse.completion_rate) as avg_rate
    FROM core_systems cs
    LEFT JOIN core_system_executions cse ON cse.system_id = cs.id AND cse.hospital_id=?
    GROUP BY cs.category
  `).all(hospitalId);
  res.json(rows);
});

// ========== 三级查房 ==========
router.get('/ward-rounds', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const page = Number(req.query.page) || 1;
  const pageSize = Number(req.query.pageSize) || 20;
  const offset = (page - 1) * pageSize;

  const total = (db.prepare('SELECT COUNT(*) as c FROM ward_rounds WHERE hospital_id=?').get(hospitalId) as any).c;
  const rows = db.prepare(`
    SELECT wr.*, d.name as dept_name
    FROM ward_rounds wr
    JOIN departments d ON wr.department_id = d.id
    WHERE wr.hospital_id=?
    ORDER BY wr.round_date DESC
    LIMIT ? OFFSET ?
  `).all(hospitalId, pageSize, offset);

  res.json({ total, page, pageSize, data: rows });
});

router.get('/ward-rounds/stats', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const rows = db.prepare(`
    SELECT round_level,
      COUNT(*) as count,
      AVG(record_quality) as avg_quality,
      SUM(CASE WHEN issues IS NOT NULL THEN 1 ELSE 0 END) as issue_count
    FROM ward_rounds WHERE hospital_id=?
    GROUP BY round_level
  `).all(hospitalId);
  res.json(rows);
});

// ========== 病历质量 ==========
router.get('/medical-records', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const page = Number(req.query.page) || 1;
  const pageSize = Number(req.query.pageSize) || 20;
  const offset = (page - 1) * pageSize;

  const total = (db.prepare('SELECT COUNT(*) as c FROM medical_records WHERE hospital_id=?').get(hospitalId) as any).c;
  const rows = db.prepare(`
    SELECT mr.*, d.name as dept_name
    FROM medical_records mr
    JOIN departments d ON mr.department_id = d.id
    WHERE mr.hospital_id=?
    ORDER BY mr.check_date DESC
    LIMIT ? OFFSET ?
  `).all(hospitalId, pageSize, offset);

  res.json({ total, page, pageSize, data: rows });
});

router.get('/medical-records/stats', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const rows = db.prepare(`
    SELECT d.name as dept_name,
      COUNT(*) as count,
      AVG(mr.score) as avg_score,
      SUM(CASE WHEN mr.status='甲级' THEN 1 ELSE 0 END) as grade_a,
      SUM(CASE WHEN mr.status='乙级' THEN 1 ELSE 0 END) as grade_b,
      SUM(CASE WHEN mr.status='丙级' THEN 1 ELSE 0 END) as grade_c,
      SUM(mr.defect_count) as total_defects
    FROM medical_records mr
    JOIN departments d ON mr.department_id = d.id
    WHERE mr.hospital_id=?
    GROUP BY d.id
    ORDER BY avg_score ASC
  `).all(hospitalId);
  res.json(rows);
});

// ========== 手术管理 ==========
router.get('/surgeries', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const page = Number(req.query.page) || 1;
  const pageSize = Number(req.query.pageSize) || 20;
  const offset = (page - 1) * pageSize;

  const total = (db.prepare('SELECT COUNT(*) as c FROM surgeries WHERE hospital_id=?').get(hospitalId) as any).c;
  const rows = db.prepare(`
    SELECT s.*, d.name as dept_name
    FROM surgeries s
    JOIN departments d ON s.department_id = d.id
    WHERE s.hospital_id=?
    ORDER BY s.surgery_date DESC
    LIMIT ? OFFSET ?
  `).all(hospitalId, pageSize, offset);

  res.json({ total, page, pageSize, data: rows });
});

router.get('/surgeries/stats', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const levelStats = db.prepare(`
    SELECT surgery_level,
      COUNT(*) as count,
      SUM(CASE WHEN safety_checklist=1 THEN 1 ELSE 0 END) as checked,
      SUM(CASE WHEN complications IS NOT NULL THEN 1 ELSE 0 END) as complications
    FROM surgeries WHERE hospital_id=?
    GROUP BY surgery_level
  `).all(hospitalId);
  res.json(levelStats);
});

// ========== 合理用药 ==========
router.get('/drug-usage', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const page = Number(req.query.page) || 1;
  const pageSize = Number(req.query.pageSize) || 20;
  const offset = (page - 1) * pageSize;

  const total = (db.prepare('SELECT COUNT(*) as c FROM drug_usages WHERE hospital_id=?').get(hospitalId) as any).c;
  const rows = db.prepare(`
    SELECT du.*, d.name as dept_name
    FROM drug_usages du
    JOIN departments d ON du.department_id = d.id
    WHERE du.hospital_id=?
    ORDER BY du.record_month DESC, du.unreasonable_count DESC
    LIMIT ? OFFSET ?
  `).all(hospitalId, pageSize, offset);

  res.json({ total, page, pageSize, data: rows });
});

router.get('/drug-usage/stats', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const rows = db.prepare(`
    SELECT drug_category,
      AVG(usage_rate) as avg_usage,
      AVG(ddd_value) as avg_ddd,
      SUM(audit_count) as total_audit,
      SUM(unreasonable_count) as total_unreasonable,
      ROUND(SUM(unreasonable_count)*100.0/SUM(audit_count), 1) as unreasonable_rate
    FROM drug_usages WHERE hospital_id=?
    GROUP BY drug_category
  `).all(hospitalId);
  res.json(rows);
});

// ========== 预警管理 ==========
router.get('/alerts', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const status = req.query.status;
  let query = `
    SELECT a.*, d.name as dept_name, i.name as indicator_name, i.unit as indicator_unit
    FROM alerts a
    LEFT JOIN departments d ON a.department_id = d.id
    LEFT JOIN indicators i ON a.indicator_id = i.id
    WHERE a.hospital_id=?
  `;
  const params: any[] = [hospitalId];
  if (status && status !== '全部') {
    query += ' AND a.status=?';
    params.push(status);
  }
  query += ` ORDER BY CASE a.level WHEN '红色' THEN 1 WHEN '橙色' THEN 2 WHEN '黄色' THEN 3 END, a.created_at DESC`;

  const rows = db.prepare(query).all(...params);
  res.json(rows);
});

router.put('/alerts/:id/handle', (req, res) => {
  const { id } = req.params;
  const { handler, status } = req.body;
  db.prepare('UPDATE alerts SET handler=?, status=?, handled_at=datetime("now","localtime") WHERE id=?')
    .run(handler, status, id);
  res.json({ success: true });
});

// ========== 医务管理功能清单 ==========
router.get('/medical-admin', (_req, res) => {
  const modules = db.prepare('SELECT * FROM medical_admin_modules ORDER BY sort_order').all() as any[];
  const functions = db.prepare('SELECT * FROM medical_admin_functions ORDER BY module_id, sort_order').all() as any[];

  const result = modules.map(mod => ({
    ...mod,
    is_required: !!mod.is_required,
    functions: (() => {
      const funcMap: Record<string, any> = {};
      functions.filter(f => f.module_id === mod.id).forEach(f => {
        if (!funcMap[f.function_name]) {
          funcMap[f.function_name] = { functionName: f.function_name, subFunctions: [] };
        }
        funcMap[f.function_name].subFunctions.push({
          name: f.sub_function_name,
          quote: f.quote,
          isYunnanFirst: !!f.is_yunnan_first,
          isRequired: !!f.is_required,
        });
      });
      return Object.values(funcMap);
    })(),
  }));

  const grouped = {
    basic: result.filter(m => m.version === 'basic'),
    flagship: result.filter(m => m.version === 'flagship'),
    safety: result.filter(m => m.version === 'safety'),
  };

  const stats = {
    totalModules: modules.length,
    totalFunctions: functions.length,
    yunnanFirst: functions.filter(f => f.is_yunnan_first).length,
    basicModules: grouped.basic.length,
    flagshipModules: grouped.flagship.length,
    safetyModules: grouped.safety.length,
  };

  res.json({ stats, ...grouped });
});

// ========== 医务管理模块活动数据 ==========
router.get('/medical-admin/module/:index/activities', (req, res) => {
  const moduleIndex = Number(req.params.index);
  const hospitalId = req.query.hospitalId || 1;
  const version = req.query.version || 'flagship';

  const mod = db.prepare('SELECT id, module_name FROM medical_admin_modules WHERE module_index=? AND version=?').get(moduleIndex, version) as any;
  if (!mod) { res.json({ stats: [], activities: [] }); return; }

  const activities = db.prepare(`
    SELECT * FROM medical_admin_activities
    WHERE module_id=? AND hospital_id=?
    ORDER BY created_date DESC
  `).all(mod.id, hospitalId) as any[];

  // 构建统计卡片
  const statusCounts: Record<string, number> = {};
  activities.forEach(a => { statusCounts[a.status] = (statusCounts[a.status] || 0) + 1; });

  const total = activities.length;
  const completed = (statusCounts['已完成'] || 0) + (statusCounts['已整改'] || 0) + (statusCounts['已干预'] || 0) + (statusCounts['已处理'] || 0);
  const inProgress = (statusCounts['进行中'] || 0) + (statusCounts['分析中'] || 0) + (statusCounts['调解中'] || 0) + (statusCounts['诉讼中'] || 0);
  const highPriority = activities.filter(a => a.priority === '高').length;
  const completionRate = total > 0 ? Math.round((completed / total) * 1000) / 10 : 0;

  // 按活动类型统计
  const typeStats: Record<string, number> = {};
  activities.forEach(a => { typeStats[a.activity_type] = (typeStats[a.activity_type] || 0) + 1; });

  res.json({
    moduleName: mod.module_name,
    stats: [
      { label: '活动总数', value: total, icon: 'total', color: '#1677ff' },
      { label: '已完成', value: completed, icon: 'completed', color: '#52c41a' },
      { label: '进行中', value: inProgress, icon: 'progress', color: '#faad14' },
      { label: '高优先级', value: highPriority, icon: 'priority', color: '#ff4d4f' },
      { label: '完成率', value: completionRate, suffix: '%', icon: 'rate', color: '#722ed1' },
    ],
    typeStats: Object.entries(typeStats).map(([type, count]) => ({ type, count })),
    activities,
  });
});

// ========== 三级公立医院绩效考核 ==========
router.get('/ph-assessment/overview', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;

  const hospital = db.prepare('SELECT * FROM hospitals WHERE id=?').get(hospitalId) as any;

  // 维度统计
  const dimensions = db.prepare(`
    SELECT i.dimension,
      COUNT(*) as total,
      SUM(CASE WHEN i.is_national_monitor=1 THEN 1 ELSE 0 END) as monitor_count,
      AVG(s.score) as avg_score,
      AVG(s.current_value) as avg_value,
      SUM(CASE WHEN s.status='优秀' THEN 1 ELSE 0 END) as excellent,
      SUM(CASE WHEN s.status='达标' THEN 1 ELSE 0 END) as compliant,
      SUM(CASE WHEN s.status='待改进' THEN 1 ELSE 0 END) as need_improve,
      SUM(CASE WHEN s.status='不达标' THEN 1 ELSE 0 END) as noncompliant,
      AVG(CASE WHEN s.rank_national > 0 THEN s.rank_national END) as avg_rank
    FROM ph_assessment_indicators i
    JOIN ph_assessment_scores s ON s.indicator_id = i.id AND s.hospital_id=?
    GROUP BY i.dimension
  `).all(hospitalId) as any[];

  // 总体统计
  const overall = db.prepare(`
    SELECT
      COUNT(*) as total,
      SUM(CASE WHEN i.is_national_monitor=1 THEN 1 ELSE 0 END) as monitor_total,
      AVG(s.score) as avg_score,
      SUM(CASE WHEN s.status='优秀' THEN 1 ELSE 0 END) as excellent,
      SUM(CASE WHEN s.status='达标' THEN 1 ELSE 0 END) as compliant,
      SUM(CASE WHEN s.status='待改进' THEN 1 ELSE 0 END) as need_improve,
      SUM(CASE WHEN s.status='不达标' THEN 1 ELSE 0 END) as noncompliant,
      AVG(CASE WHEN s.rank_national > 0 THEN s.rank_national END) as avg_rank,
      SUM(CASE WHEN s.trend='上升' THEN 1 ELSE 0 END) as rising,
      SUM(CASE WHEN s.trend='下降' THEN 1 ELSE 0 END) as declining
    FROM ph_assessment_indicators i
    JOIN ph_assessment_scores s ON s.indicator_id = i.id AND s.hospital_id=?
  `).get(hospitalId) as any;

  // 趋势数据（模拟6个考核周期）
  const periodTrends = [
    { period: '2024年下半年', score: Math.round(((overall?.avg_score || 80) - 4) * 10) / 10 },
    { period: '2025年上半年', score: Math.round(((overall?.avg_score || 80) - 2.5) * 10) / 10 },
    { period: '2025年下半年', score: Math.round(((overall?.avg_score || 80) - 1) * 10) / 10 },
    { period: '2026年上半年', score: Math.round((overall?.avg_score || 80) * 10) / 10 },
  ];

  // 排名信息
  const rankInfo = db.prepare(`
    SELECT AVG(rank_national) as avg_national_rank,
           AVG(rank_province) as avg_province_rank,
           COUNT(CASE WHEN rank_national <= 500 THEN 1 END) as top500_count,
           COUNT(CASE WHEN rank_province <= 20 THEN 1 END) as top20_province
    FROM ph_assessment_scores WHERE hospital_id=?
  `).get(hospitalId) as any;

  // 考核等级判定
  const avgScore = overall?.avg_score || 0;
  let grade = 'C级';
  let gradeDesc = '考核得分60-75分';
  if (avgScore >= 90) { grade = 'A++'; gradeDesc = '考核得分≥90分，全国排名前10%'; }
  else if (avgScore >= 85) { grade = 'A+'; gradeDesc = '考核得分85-89分，全国排名前20%'; }
  else if (avgScore >= 80) { grade = 'A'; gradeDesc = '考核得分80-84分，全国排名前30%'; }
  else if (avgScore >= 75) { grade = 'B+'; gradeDesc = '考核得分75-79分，全国排名前50%'; }
  else if (avgScore >= 70) { grade = 'B'; gradeDesc = '考核得分70-74分，全国排名前70%'; }
  else if (avgScore >= 60) { grade = 'C'; gradeDesc = '考核得分60-69分，全国排名前90%'; }

  res.json({
    hospital,
    dimensions,
    overall,
    periodTrends,
    rankInfo,
    grade,
    gradeDesc,
    avgScore: Math.round(avgScore * 10) / 10,
  });
});

router.get('/ph-assessment/indicators', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const dimension = req.query.dimension;

  let query = `
    SELECT i.*, s.current_value, s.score, s.max_score, s.national_avg, s.province_avg,
           s.rank_national, s.rank_province, s.trend, s.status, s.eval_period,
           s.data_source, s.remark
    FROM ph_assessment_indicators i
    LEFT JOIN ph_assessment_scores s ON s.indicator_id = i.id AND s.hospital_id=?
  `;
  const params: any[] = [hospitalId];
  if (dimension && dimension !== '全部') {
    query += ' WHERE i.dimension=?';
    params.push(dimension);
  }
  query += ' ORDER BY i.dimension, i.sort_order';

  const rows = db.prepare(query).all(...params);

  // 按维度分组
  const grouped: Record<string, any[]> = {};
  rows.forEach((r: any) => {
    if (!grouped[r.dimension]) grouped[r.dimension] = [];
    grouped[r.dimension].push({
      ...r,
      is_national_monitor: !!r.is_national_monitor,
    });
  });

  res.json({
    dimensions: Object.entries(grouped).map(([dim, indicators]) => ({
      dimension: dim,
      count: indicators.length,
      monitorCount: indicators.filter(i => i.is_national_monitor).length,
      avgScore: Math.round(indicators.reduce((s, i) => s + (i.score || 0), 0) / indicators.length * 10) / 10,
      indicators,
    })),
    total: rows.length,
  });
});

router.get('/ph-assessment/indicator/:id', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const indicatorId = req.params.id;

  const indicator = db.prepare(`
    SELECT i.*, s.current_value, s.score, s.max_score, s.national_avg, s.province_avg,
           s.rank_national, s.rank_province, s.trend, s.status, s.eval_period,
           s.data_source, s.remark
    FROM ph_assessment_indicators i
    LEFT JOIN ph_assessment_scores s ON s.indicator_id = i.id AND s.hospital_id=?
    WHERE i.id=?
  `).get(hospitalId, indicatorId) as any;

  if (!indicator) { res.status(404).json({ error: '未找到该指标' }); return; }

  // 模拟历史趋势
  const baseScore = indicator.score || 80;
  const history = [
    { period: '2024年下半年', value: Math.round((baseScore - 5) * 10) / 10, rank: (indicator.rank_national || 1000) + 200 },
    { period: '2025年上半年', value: Math.round((baseScore - 3) * 10) / 10, rank: (indicator.rank_national || 1000) + 120 },
    { period: '2025年下半年', value: Math.round((baseScore - 1) * 10) / 10, rank: (indicator.rank_national || 1000) + 50 },
    { period: '2026年上半年', value: Math.round(baseScore * 10) / 10, rank: indicator.rank_national || 1000 },
  ];

  res.json({ ...indicator, is_national_monitor: !!indicator.is_national_monitor, history });
});

export default router;

// ========== 医院等级评审系统 ==========
router.get('/accreditation/overview', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;

  // 章节统计
  const chapters = db.prepare('SELECT * FROM accreditation_chapters ORDER BY sort_order').all() as any[];
  const totalIndicators = (db.prepare('SELECT COUNT(*) as c FROM accreditation_indicators').get() as any).c;
  const keyIndicators = (db.prepare('SELECT COUNT(*) as c FROM accreditation_indicators WHERE is_key=1').get() as any).c;

  // 评分统计
  const scoreStats = db.prepare(`
    SELECT status, COUNT(*) as count, AVG(compliance_rate) as avg_rate
    FROM accreditation_scores WHERE hospital_id=?
    GROUP BY status
  `).all(hospitalId) as any[];

  // 关键指标达标情况
  const keyStats = db.prepare(`
    SELECT
      COUNT(*) as total,
      SUM(CASE WHEN s.status='符合' THEN 1 ELSE 0 END) as compliant,
      SUM(CASE WHEN s.status='基本符合' THEN 1 ELSE 0 END) as partial,
      SUM(CASE WHEN s.status='不符合' THEN 1 ELSE 0 END) as noncompliant
    FROM accreditation_scores s
    JOIN accreditation_indicators i ON s.indicator_id = i.id
    WHERE s.hospital_id=? AND i.is_key=1
  `).get(hospitalId) as any;

  // 按章节统计
  const chapterStats = db.prepare(`
    SELECT c.id, c.part, c.chapter_number, c.chapter_name,
      COUNT(DISTINCT i.id) as total_indicators,
      COUNT(DISTINCT CASE WHEN i.is_key=1 THEN i.id END) as key_indicators,
      AVG(s.compliance_rate) as avg_rate,
      SUM(CASE WHEN s.status='符合' THEN 1 ELSE 0 END) as compliant,
      SUM(CASE WHEN s.status='基本符合' THEN 1 ELSE 0 END) as partial,
      SUM(CASE WHEN s.status='不符合' THEN 1 ELSE 0 END) as noncompliant
    FROM accreditation_chapters c
    JOIN accreditation_sections sec ON sec.chapter_id = c.id
    JOIN accreditation_indicators i ON i.section_id = sec.id
    JOIN accreditation_scores s ON s.indicator_id = i.id AND s.hospital_id=?
    GROUP BY c.id
    ORDER BY c.sort_order
  `).all(hospitalId);

  // 按分类统计
  const categoryStats = db.prepare(`
    SELECT i.category,
      COUNT(*) as total,
      AVG(s.compliance_rate) as avg_rate,
      SUM(CASE WHEN s.status='符合' THEN 1 ELSE 0 END) as compliant,
      SUM(CASE WHEN s.status='基本符合' THEN 1 ELSE 0 END) as partial,
      SUM(CASE WHEN s.status='不符合' THEN 1 ELSE 0 END) as noncompliant
    FROM accreditation_indicators i
    JOIN accreditation_scores s ON s.indicator_id = i.id AND s.hospital_id=?
    GROUP BY i.category
    ORDER BY avg_rate DESC
  `).all(hospitalId);

  // 评审等级判定
  const overallRate = scoreStats.length > 0
    ? Math.round(scoreStats.reduce((s: number, r: any) => s + r.avg_rate * r.count, 0) / scoreStats.reduce((s: number, r: any) => s + r.count, 0) * 10) / 10
    : 0;
  const keyCompliantRate = keyStats?.total > 0 ? Math.round((keyStats.compliant / keyStats.total) * 1000) / 10 : 0;
  const excellentRate = scoreStats.length > 0
    ? Math.round((scoreStats.find((s: any) => s.status === '符合')?.count || 0) / scoreStats.reduce((s: number, r: any) => s + r.count, 0) * 1000) / 10
    : 0;

  let grade = '丙等';
  let gradeDesc = '符合度≥70%，关键指标≥70%';
  if (overallRate >= 90 && keyCompliantRate >= 90 && excellentRate >= 20) {
    grade = '甲等';
    gradeDesc = '符合度≥90%，关键指标符合率≥90%且优秀率≥20%';
  } else if (overallRate >= 80 && keyCompliantRate >= 80) {
    grade = '乙等';
    gradeDesc = '符合度≥80%，关键指标符合率≥80%';
  }

  res.json({
    chapters,
    totalIndicators,
    keyIndicators,
    scoreStats,
    keyStats,
    chapterStats,
    categoryStats,
    overallRate,
    keyCompliantRate,
    excellentRate,
    grade,
    gradeDesc,
  });
});

router.get('/accreditation/chapters', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const chapters = db.prepare('SELECT * FROM accreditation_chapters ORDER BY sort_order').all() as any[];

  const result = chapters.map(chap => {
    const sections = db.prepare('SELECT * FROM accreditation_sections WHERE chapter_id=? ORDER BY sort_order').all(chap.id) as any[];
    const sectionsWithData = sections.map(sec => {
      const indicators = db.prepare(`
        SELECT i.*, s.score, s.compliance_rate, s.status, s.evaluator, s.eval_date, s.evidence, s.issues
        FROM accreditation_indicators i
        LEFT JOIN accreditation_scores s ON s.indicator_id = i.id AND s.hospital_id=?
        WHERE i.section_id=?
        ORDER BY i.sort_order
      `).all(hospitalId, sec.id) as any[];
      return { ...sec, indicators };
    });
    return { ...chap, sections: sectionsWithData };
  });

  res.json(result);
});

router.get('/accreditation/section/:id', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const sectionId = req.params.id;

  const section = db.prepare('SELECT * FROM accreditation_sections WHERE id=?').get(sectionId) as any;
  if (!section) { res.status(404).json({ error: '未找到该章节' }); return; }

  const indicators = db.prepare(`
    SELECT i.*, s.score, s.compliance_rate, s.status, s.evaluator, s.eval_date, s.evidence, s.issues
    FROM accreditation_indicators i
    LEFT JOIN accreditation_scores s ON s.indicator_id = i.id AND s.hospital_id=?
    WHERE i.section_id=?
    ORDER BY i.sort_order
  `).all(hospitalId, sectionId);

  res.json({ ...section, indicators });
});

// ========== DRG医保支付 ==========
router.get('/drg/stats', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const rows = db.prepare(`
    SELECT drg_group, drg_name,
      SUM(case_count) as total_cases,
      AVG(avg_cost) as avg_cost,
      AVG(standard_cost) as avg_std_cost,
      AVG(deviation_rate) as avg_deviation,
      AVG(cmi) as avg_cmi,
      AVG(weight) as avg_weight,
      SUM(low_risk_death) as low_risk_deaths
    FROM drg_cases WHERE hospital_id=?
    GROUP BY drg_group, drg_name
    ORDER BY total_cases DESC
  `).all(hospitalId);
  res.json(rows);
});

router.get('/drg/monthly', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const rows = db.prepare(`
    SELECT record_month,
      SUM(case_count) as total_cases,
      AVG(avg_cost) as avg_cost,
      AVG(cmi) as avg_cmi,
      SUM(low_risk_death) as low_risk_deaths,
      SUM(CASE WHEN deviation_rate > 10 THEN case_count ELSE 0 END) as over_budget_cases
    FROM drg_cases WHERE hospital_id=?
    GROUP BY record_month
    ORDER BY record_month
  `).all(hospitalId);
  res.json(rows);
});

router.get('/drg/department', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const rows = db.prepare(`
    SELECT d.name as dept_name,
      SUM(dc.case_count) as total_cases,
      AVG(dc.avg_cost) as avg_cost,
      AVG(dc.cmi) as avg_cmi,
      AVG(dc.deviation_rate) as avg_deviation
    FROM drg_cases dc
    JOIN departments d ON dc.department_id = d.id
    WHERE dc.hospital_id=?
    GROUP BY d.id
    ORDER BY total_cases DESC
  `).all(hospitalId);
  res.json(rows);
});

router.get('/drg/cases', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const page = Number(req.query.page) || 1;
  const pageSize = Number(req.query.pageSize) || 20;
  const offset = (page - 1) * pageSize;
  const total = (db.prepare('SELECT COUNT(*) as c FROM drg_cases WHERE hospital_id=?').get(hospitalId) as any).c;
  const rows = db.prepare(`
    SELECT dc.*, d.name as dept_name
    FROM drg_cases dc
    JOIN departments d ON dc.department_id = d.id
    WHERE dc.hospital_id=?
    ORDER BY dc.record_month DESC, dc.case_count DESC
    LIMIT ? OFFSET ?
  `).all(hospitalId, pageSize, offset);
  res.json({ total, page, pageSize, data: rows });
});

// ========== 病案首页质控 ==========
router.get('/homepage-qc/stats', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const overall = db.prepare(`
    SELECT
      COUNT(*) as total,
      AVG(score) as avg_score,
      SUM(CASE WHEN status='甲级' THEN 1 ELSE 0 END) as grade_a,
      SUM(CASE WHEN status='乙级' THEN 1 ELSE 0 END) as grade_b,
      SUM(CASE WHEN status='丙级' THEN 1 ELSE 0 END) as grade_c,
      SUM(defect_count) as total_defects
    FROM homepage_qc_records WHERE hospital_id=?
  `).get(hospitalId) as any;

  const deptStats = db.prepare(`
    SELECT d.name as dept_name,
      COUNT(*) as total,
      AVG(score) as avg_score,
      SUM(CASE WHEN status='甲级' THEN 1 ELSE 0 END) as grade_a,
      SUM(defect_count) as defects
    FROM homepage_qc_records hq
    JOIN departments d ON hq.department_id = d.id
    WHERE hq.hospital_id=?
    GROUP BY d.id
    ORDER BY avg_score ASC
  `).all(hospitalId);

  const typeStats = db.prepare(`
    SELECT qc_type,
      COUNT(*) as count,
      AVG(score) as avg_score,
      SUM(defect_count) as defects
    FROM homepage_qc_records WHERE hospital_id=?
    GROUP BY qc_type
  `).all(hospitalId);

  res.json({ overall, deptStats, typeStats });
});

router.get('/homepage-qc/cases', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const page = Number(req.query.page) || 1;
  const pageSize = Number(req.query.pageSize) || 20;
  const offset = (page - 1) * pageSize;
  const total = (db.prepare('SELECT COUNT(*) as c FROM homepage_qc_records WHERE hospital_id=?').get(hospitalId) as any).c;
  const rows = db.prepare(`
    SELECT hq.*, d.name as dept_name
    FROM homepage_qc_records hq
    JOIN departments d ON hq.department_id = d.id
    WHERE hq.hospital_id=?
    ORDER BY hq.check_date DESC
    LIMIT ? OFFSET ?
  `).all(hospitalId, pageSize, offset);
  res.json({ total, page, pageSize, data: rows });
});

// ========== 病历内涵质控 ==========
router.get('/record-qc/stats', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const overall = db.prepare(`
    SELECT
      COUNT(*) as total,
      AVG(score) as avg_score,
      AVG(diagnosis_logic) as avg_diag,
      AVG(treatment_rationality) as avg_treat,
      AVG(record_timeliness) as avg_time,
      AVG(logic_consistency) as avg_logic,
      SUM(CASE WHEN status='优秀' THEN 1 ELSE 0 END) as excellent,
      SUM(CASE WHEN status='合格' THEN 1 ELSE 0 END) as qualified,
      SUM(CASE WHEN status='需整改' THEN 1 ELSE 0 END) as need_fix,
      SUM(defect_count) as total_defects
    FROM record_qc_tasks WHERE hospital_id=?
  `).get(hospitalId) as any;

  const deptStats = db.prepare(`
    SELECT d.name as dept_name,
      COUNT(*) as total,
      AVG(score) as avg_score,
      SUM(CASE WHEN status='需整改' THEN 1 ELSE 0 END) as need_fix
    FROM record_qc_tasks rq
    JOIN departments d ON rq.department_id = d.id
    WHERE rq.hospital_id=?
    GROUP BY d.id
    ORDER BY avg_score ASC
  `).all(hospitalId);

  const typeStats = db.prepare(`
    SELECT qc_type,
      COUNT(*) as count,
      AVG(score) as avg_score
    FROM record_qc_tasks WHERE hospital_id=?
    GROUP BY qc_type
  `).all(hospitalId);

  res.json({ overall, deptStats, typeStats });
});

router.get('/record-qc/cases', (req, res) => {
  const hospitalId = req.query.hospitalId || 1;
  const page = Number(req.query.page) || 1;
  const pageSize = Number(req.query.pageSize) || 20;
  const offset = (page - 1) * pageSize;
  const total = (db.prepare('SELECT COUNT(*) as c FROM record_qc_tasks WHERE hospital_id=?').get(hospitalId) as any).c;
  const rows = db.prepare(`
    SELECT rq.*, d.name as dept_name
    FROM record_qc_tasks rq
    JOIN departments d ON rq.department_id = d.id
    WHERE rq.hospital_id=?
    ORDER BY rq.qc_date DESC
    LIMIT ? OFFSET ?
  `).all(hospitalId, pageSize, offset);
  res.json({ total, page, pageSize, data: rows });
});
