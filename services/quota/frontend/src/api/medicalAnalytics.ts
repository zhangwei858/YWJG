/**
 * 运营决策中心 API（task-009 第1期：监测总览 + 筛选字典）
 * 后续期次函数位：
 *   getDiseaseGroupAnalysis()  → GET /medical-analytics/disease-groups     第2期 DRG病组分析
 *   getDeptAnalysis()          → GET /medical-analytics/dept-analysis      第3期 科室分析
 *   getGuokaoIndicators()      → GET /medical-analytics/guokao             第4期 国考指标
 *   getQualityMonitoring()     → GET /medical-analytics/quality            第5期 医疗质量
 *   getSingleDisease()         → GET /medical-analytics/single-disease     第6期 单病种质量
 *   getAnalyticsRecords()      → GET /medical-analytics/records            第7期 报表导出
 */
import request from '@/utils/request'

/** KPI 指标 */
export interface AnalyticsKpi {
  total_discharges: number
  surgery_count: number
  surgery_rate: number
  level4_surgery_rate: number
  minimally_invasive_rate: number
  avg_los: number | null
  avg_cost: number | null
  death_rate: number
  noncompliant_rate: number
  low_risk_death_rate: number
}

/** 月度趋势点 */
export interface MonthlyTrendPoint {
  month: string
  discharges: number
  avg_los: number | null
  avg_cost: number | null
}

/** 占比分布项 */
export interface DistributionItem {
  code: string
  name: string
  count: number
}

/** 性别/年龄分组项 */
export interface GenderAgeItem {
  gender: string
  age_group: string
  count: number
}

/** 监测总览返回 */
export interface AnalyticsOverview {
  kpi: AnalyticsKpi
  monthly_trend: MonthlyTrendPoint[]
  pay_distribution: DistributionItem[]
  admission_distribution: DistributionItem[]
  gender_age: GenderAgeItem[]
}

/** 筛选字典 */
export interface AnalyticsFilters {
  departments: Array<{ dept_code: string; dept_name: string; discharges: number }>
  months: string[]
}

export interface AnalyticsQuery {
  month_start?: string
  month_end?: string
  dept_code?: string
}

/** 获取全院监测总览 */
export function getAnalyticsOverview(params?: AnalyticsQuery) {
  return request.get<AnalyticsOverview>('/medical-analytics/overview', { params })
}

/** 获取筛选字典（科室 + 月份） */
export function getAnalyticsFilters(params?: { month_start?: string; month_end?: string }) {
  return request.get<AnalyticsFilters>('/medical-analytics/filters', { params })
}

// =====================================================
// task-010 第2期：DRG 病组分析 + 科室分析
// =====================================================

/** 病组列表项 */
export interface DiseaseGroupItem {
  dx_code: string
  dx_name: string
  case_count: number
  avg_los: number | null
  avg_cost: number | null
  death_count: number
  death_rate: number
  surgery_count: number
  dept_count: number
}

/** 科室对比项 */
export interface DeptStatItem {
  dept_code: string
  dept_name: string
  discharges: number
  surgeries: number
  surgery_rate: number
  level4_rate: number
  minimal_rate: number
  minimal_count: number
  avg_los: number | null
  avg_cost: number | null
  deaths: number
  death_rate: number
  noncompliant_rate: number
}

/** 获取病组/病种列表（分页排序筛选） */
export function getDiseaseGroups(params?: {
  month_key?: string
  dept_code?: string
  page?: number
  page_size?: number
  sort?: string
  order?: string
  keyword?: string
}) {
  return request.get<{ total: number; items: DiseaseGroupItem[] }>('/medical-analytics/disease-groups', { params })
}

/** 获取科室对比 */
export function getDeptStats(params?: { month_key?: string; sort?: string; order?: string }) {
  return request.get<{ total: number; items: DeptStatItem[] }>('/medical-analytics/dept-stats', { params })
}

// =====================================================
// task-011: 国考指标监测
// =====================================================

/** 国考指标项 */
export interface GuokaoIndicatorItem {
  indicator_code: string
  indicator_name: string
  dimension: string
  indicator_type: string
  is_national: number
  unit: string
  formula: string
  data_source: string
  computable: number
  value: number | null
  target_value: number | null
  status: string
  trend: string
  trend_pct: number | null
  month: string
}

/** 国考指标维度统计 */
export interface GuokaoDimensionItem {
  dimension_name: string
  indicator_count: number
  national_count: number
}

/** 国考指标详情 */
export interface GuokaoIndicatorDetail {
  indicator_code: string
  indicator_name: string
  dimension: string
  indicator_type: string
  is_national: number
  unit: string
  formula: string
  data_source: string
  notes?: string
  orientation?: string
  computable: number
  monthly: Array<{ month: string; value: number | null }>
  dept_distribution: Array<{ dept_code: string; dept_name: string; count: number; value: number | null }>
}

/** 获取国考指标总览 */
export function getGuokaoIndicators(params?: { month_key?: string }) {
  return request.get<{
    total: number
    national_count: number
    computable_count: number
    dimensions: GuokaoDimensionItem[]
    items: GuokaoIndicatorItem[]
  }>('/medical-analytics/guokao', { params })
}

/** 获取国考指标详情 */
export function getGuokaoIndicatorDetail(indicator_code: string) {
  return request.get<GuokaoIndicatorDetail>(`/medical-analytics/guokao/${encodeURIComponent(indicator_code)}`)
}

// =====================================================
// task-012: 医疗质量监测
// =====================================================

/** 质量KPI汇总 */
export interface QualitySummary {
  total_cases: number
  death_count: number
  death_rate: number
  noncompliant_count: number
  noncompliant_rate: number
  long_stay_count: number
  long_stay_rate: number
  high_cost_count: number
  high_cost_rate: number
  high_cost_threshold: number | null
  replan_count: number
  replan_rate: number
  record_quality_stats: { '甲': number; '乙': number; '丙': number; '未评': number }
}

/** 质量异常病例项 */
export interface QualityAlertItem {
  id: number
  patient_no: string
  dept_name: string
  dx_name: string
  los_days: number | null
  total_cost: number | null
  discharge_way: string
  alert_type: string
  alert_type_name: string
  discharge_date: string
  gender: string
  age: string
}

/** 质量趋势项 */
export interface QualityTrendItem {
  month: string
  death_count: number
  noncompliant_count: number
  long_stay_count: number
  high_cost_count: number
}

/** 获取质量KPI汇总 */
export function getQualitySummary(params?: { month_key?: string; dept_code?: string }) {
  return request.get<QualitySummary>('/medical-analytics/quality/summary', { params })
}

/** 获取异常病例明细 */
export function getQualityAlerts(params?: {
  alert_type?: string
  month_key?: string
  dept_code?: string
  page?: number
  page_size?: number
  keyword?: string
}) {
  return request.get<{ total: number; items: QualityAlertItem[] }>('/medical-analytics/quality/alerts', { params })
}

/** 获取质量趋势 */
export function getQualityTrends(params?: { months?: number }) {
  return request.get<{ trends: QualityTrendItem[]; high_cost_threshold: number | null }>(
    '/medical-analytics/quality/trends',
    { params },
  )
}

// =====================================================
// task-013: 单病种质量
// =====================================================

/** 单病种列表项 */
export interface SingleDiseaseItem {
  disease_code: string
  disease_name: string
  system_name: string
  case_count: number
  avg_los: number | null
  avg_cost: number | null
  death_count: number
  death_rate: number
  pass_rate: number
}

/** 单病种详情 */
export interface SingleDiseaseDetail {
  disease_code: string
  disease_name: string
  system_name: string
  keywords: string
  monthly: Array<{
    month: string
    case_count: number
    avg_los: number | null
    avg_cost: number | null
    death_count: number
  }>
  dept_distribution: Array<{ dept_code: string; dept_name: string; case_count: number }>
  top_cases: Array<{
    id: number
    patient_no: string
    dept_name: string
    los_days: number | null
    total_cost: number | null
    is_death: boolean
    discharge_date: string | null
  }>
}

/** 系统分类项 */
export interface SystemCategoryItem {
  system_name: string
  disease_count: number
}

/** 获取单病种列表 */
export function getSingleDiseases(params?: {
  system_name?: string
  keyword?: string
  page?: number
  page_size?: number
  sort?: string
  order?: string
  only_with_cases?: boolean
}) {
  return request.get<{ total: number; systems: SystemCategoryItem[]; items: SingleDiseaseItem[] }>(
    '/medical-analytics/single-diseases',
    { params },
  )
}

/** 获取单病种详情 */
export function getSingleDiseaseDetail(disease_code: string) {
  return request.get<SingleDiseaseDetail>(`/medical-analytics/single-diseases/${encodeURIComponent(disease_code)}`)
}

// =====================================================
// task-014: 病案明细查询 + 导出
// =====================================================

/** 病案明细项 */
export interface MedicalRecordItem {
  id: number
  patient_no: string
  visit_count: number
  dept_name: string
  dx_code: string
  dx_name: string
  surgery_name: string
  surgery_level: string
  los_days: number | null
  total_cost: number | null
  self_pay: number | null
  discharge_way: string
  discharge_date: string | null
  gender: string
  age: string
  pay_way: string
  admission_way: string
  record_quality: string
}

/** 获取病案明细列表 */
export function getMedicalRecords(params?: {
  month_key?: string
  dept_code?: string
  keyword?: string
  has_surgery?: number
  discharge_way?: string
  min_los?: number
  max_los?: number
  min_cost?: number
  max_cost?: number
  page?: number
  page_size?: number
  sort?: string
  order?: string
}) {
  return request.get<{ total: number; items: MedicalRecordItem[] }>('/medical-analytics/records', { params })
}

/** 导出病案明细（全量） */
export function exportMedicalRecords(params?: {
  month_key?: string
  dept_code?: string
  keyword?: string
  has_surgery?: number
  discharge_way?: string
  min_los?: number
  max_los?: number
  min_cost?: number
  max_cost?: number
}) {
  return request.get<MedicalRecordItem[]>('/medical-analytics/records/export', { params })
}

// =====================================================
// 医务监管指标报表
// =====================================================

/** 指标行（费用控制/医疗服务通用） */
export interface IndicatorRow {
  type: string
  name: string
  current_value: number | null
  previous_value: number | null
  same_period_value: number | null
  mom_change: number | null
  benchmark: number | null
}

/** DRG结构报表项 */
export interface DrgStructureItem {
  drg_code: string
  drg_name: string
  weight: number | null
  disease_type: string
  total_weight: number | null
  case_count: number
  avg_los: number | null
  avg_cost: number | null
  risk_level: string
}

/** 费用控制指标报表 */
export function getCostControlReport(params?: { month_key?: string }) {
  return request.get<{ period: Record<string, string>; total_cases: number; indicators: IndicatorRow[] }>('/medical-analytics/indicator-reports/cost-control', { params })
}

/** 医疗服务与安全指标报表 */
export function getMedicalServiceReport(params?: { month_key?: string }) {
  return request.get<{ period: Record<string, string>; total_cases: number; indicators: IndicatorRow[] }>('/medical-analytics/indicator-reports/medical-service', { params })
}

/** DRG疾病结构报表（已开展/未开展） */
export function getDrgStructureReport(params: { month_key?: string; status: 'active' | 'inactive'; page?: number; page_size?: number }) {
  return request.get<{ period: string | null; status: string; total: number; items: DrgStructureItem[] }>('/medical-analytics/indicator-reports/drg-structure', { params })
}

/** 导出指标报表 */
export function exportIndicatorReport(params: { report_type: string; month_key?: string }) {
  return request.get<{ total: number; items: Record<string, any>[] }>('/medical-analytics/indicator-reports/export', { params })
}

// =====================================================
// 手术级别查询（医疗服务分析子界面）
// =====================================================

/** 手术级别查询记录项 */
export interface SurgeryRecord {
  id: number
  patient_no: string
  dept_name: string
  dx_code: string
  dx_name: string
  surgery_name: string
  surgery_level: string
  los_days: number | null
  total_cost: number | null
  self_pay: number | null
  discharge_way: string
  discharge_date: string | null
  gender: string
  age: string
  pay_way: string
  admission_way: string
  record_quality: string
}

/** 手术级别查询 */
export function getSurgeryLevelRecords(params?: {
  keyword?: string
  surgery_level?: number
  dept_code?: string
  month_key?: string
  page: number
  page_size: number
}) {
  return request.get<{ items: SurgeryRecord[]; total: number }>('/medical-analytics/surgery-level-query', { params })
}

// =====================================================
// HQMS 单病种质量报表（规则表 drg.t_drg_hqms_single_disease）
// =====================================================

/** HQMS 单病种质量行 */
export interface HqmsSingleDiseaseRow {
  disease_code: string
  disease: string
  system: string
  total: number
  deaths: number
  mortality_ratio: number | null
  avg_los: number | null
  avg_cost: number | null
  avg_drug: number | null
  avg_material: number | null
  drug_ratio: number | null
  material_ratio: number | null
  antibiotic_used: number
  antibiotic_ratio: number | null
}

/** HQMS 单病种质量报表 */
export function getHqmsSingleDiseaseReport(params?: { month_key?: string }) {
  return request.get<{ month_key: string | null; total_cases: number; items: HqmsSingleDiseaseRow[] }>(
    '/medical-analytics/hqms-single-disease',
    { params },
  )
}
