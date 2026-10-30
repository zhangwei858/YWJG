/**
 * 质量安全模块 API（质量分析 + 督导检查 + 不良事件 + 医德医风）
 *
 * 注：本文件为 quota 服务同名模块的共享拷贝。
 *   - supervisions / incidents / virtues 路由本体在 administration 服务（本服务后端无路由）；
 *   - /quality 系路由本服务后端存在，trends/dept-summary 返回与 quota 同源的包装形状
 *     （QualityTrendResult / QualityDeptSummary，SQL 见 services/bern-drg/backend/src/sql/quality.py）。
 */
import request from '@/utils/request'
import type { PageDetail } from './types'

// =====================================================
// 督导检查
// =====================================================

/** 督导计划 */
export interface SupervisionPlan {
  id: number
  plan_name: string
  check_type: string
  check_type_name: string
  frequency: string
  start_date: string
  end_date: string | null
  target_dept_ids: number[]
  inspector_ids: number[]
  status: number
  status_name: string
  created_at: string
}

/** 督导记录 */
export interface SupervisionRecord {
  id: number
  plan_id: number
  plan_name: string
  physician_id: number
  physician_name: string
  physician_code: string
  dept_id: number
  dept_name: string
  check_type: string
  check_type_name: string
  check_date: string
  status: number
  status_name: string
  result: number | null
  result_name: string
  issue_desc: string
  rectification_deadline: string | null
  rectification_result: string
  rectified_at: string | null
  inspector_id: number | null
  created_at: string
}

export interface SupervisionStatistics {
  status_distribution: Record<string, number>
  type_distribution: Array<{ check_type: string; check_type_name: string; count: number }>
  pass_rate: number
  total_checked: number
  pending_rectification: number
}

/** 创建督导计划响应 */
export interface SupervisionPlanCreated {
  plan_id: number
  plan_name: string
}

/** 我的督导任务行 */
export interface SupervisionTask {
  id: number
  plan_name: string
  physician_name: string
  dept_name: string
  check_type: string
  check_type_name: string
  check_date: string | null
  status: number
  status_name: string
}

/** 待整改行 */
export interface PendingRectification {
  id: number
  plan_name: string
  physician_name: string
  dept_name: string
  check_type: string
  check_type_name: string
  result: number | null
  result_name: string
  issue_desc: string
  rectification_deadline: string | null
  is_overdue: boolean
}

/** 流程操作响应（执行/整改提交/复核共用） */
export interface SupervisionRecordOp {
  record_id: number
  status: number
  status_name: string
}

export function getSupervisionPlans() {
  return request.get<SupervisionPlan[]>('/supervisions/plans')
}

export function createSupervisionPlan(data: Partial<SupervisionPlan>) {
  return request.post<SupervisionPlanCreated>('/supervisions/plans', data)
}

export function toggleSupervisionPlan(planId: number, status: number) {
  return request.patch<void>(`/supervisions/plans/${planId}/toggle`, null, {
    params: { status },
  })
}

export function getSupervisionRecords(params: {
  plan_id?: number
  dept_id?: number
  check_type?: string
  status?: number
  start_date?: string
  end_date?: string
  page?: number
  page_size?: number
}) {
  return request.get<PageDetail<SupervisionRecord>>('/supervisions/records', { params })
}

export function executeSupervisionRecord(recordId: number, data: {
  result: number
  issue_desc?: string
  rectification_deadline?: string
}) {
  return request.post<SupervisionRecordOp>(`/supervisions/records/${recordId}/execute`, data)
}

export function submitRectification(recordId: number, data: {
  rectification_result: string
  rectification_file?: string
}) {
  return request.post<SupervisionRecordOp>(`/supervisions/records/${recordId}/rectification`, data)
}

export function verifyRectification(recordId: number, data: { passed: boolean }) {
  return request.post<SupervisionRecordOp>(`/supervisions/records/${recordId}/verify`, data)
}

export function getMySupervisionTasks() {
  return request.get<SupervisionTask[]>('/supervisions/my-tasks')
}

export function getPendingRectifications() {
  return request.get<PendingRectification[]>('/supervisions/pending')
}

export function getSupervisionStatistics() {
  return request.get<SupervisionStatistics>('/supervisions/statistics')
}

// =====================================================
// 不良事件
// =====================================================

/** 不良事件 */
export interface Incident {
  id: number
  report_no: string
  physician_id: number | null
  physician_name: string
  dept_id: number
  dept_name: string
  incident_type: string
  incident_type_name: string
  incident_level: number
  incident_level_name: string
  occur_time: string
  description: string
  status: number
  status_name: string
  is_anonymous: number
  created_at: string
  rectified_at: string | null
  investigator_id: number | null
  investigation_result: string
  root_cause: string
  rectification_plan: string
  patient_influence: string
  immediate_measure: string
  reporter_id: number
}

export interface IncidentStatistics {
  level_distribution: Record<string, number>
  type_distribution: Array<{ incident_type: string; incident_type_name: string; count: number }>
  status_distribution: Record<string, number>
  total: number
}

/** 不良事件列表行（后端 brief 格式，详情字段的子集） */
export interface IncidentBrief {
  id: number
  report_no: string
  physician_id: number | null
  physician_name: string
  dept_id: number
  dept_name: string
  incident_type: string
  incident_type_name: string
  incident_level: number
  incident_level_name: string
  occur_time: string | null
  description: string
  status: number
  status_name: string
  is_anonymous: number
  created_at: string | null
}

/** 我的上报记录行 */
export interface IncidentBriefMine {
  id: number
  report_no: string
  incident_type: string
  incident_type_name: string
  incident_level: number
  incident_level_name: string
  occur_time: string | null
  description: string
  status: number
  status_name: string
  dept_name: string
  created_at: string | null
}

/** 不良事件流程操作响应（上报/调查/整改共用） */
export interface IncidentOp {
  incident_id: number
  report_no?: string
  status: number
  status_name: string
}

export function getIncidents(params: {
  dept_id?: number
  incident_type?: string
  incident_level?: number
  status?: number
  start_date?: string
  end_date?: string
  page?: number
  page_size?: number
}) {
  return request.get<PageDetail<IncidentBrief>>('/incidents', { params })
}

export function reportIncident(data: {
  physician_id?: number
  dept_id: number
  incident_type: string
  incident_level: number
  occur_time: string
  description: string
  patient_influence?: string
  immediate_measure?: string
  is_anonymous: number
}) {
  return request.post<IncidentOp>('/incidents/report', data)
}

export function getIncident(incidentId: number) {
  return request.get<Incident>(`/incidents/${incidentId}`)
}

export function investigateIncident(incidentId: number, data: {
  investigator_id?: number
  investigation_result?: string
  root_cause?: string
}) {
  return request.post<IncidentOp>(`/incidents/${incidentId}/investigate`, data)
}

export function rectifyIncident(incidentId: number, data: { rectification_plan: string }) {
  return request.post<IncidentOp>(`/incidents/${incidentId}/rectify`, data)
}

export function getMyReports() {
  return request.get<IncidentBriefMine[]>('/incidents/my-reports')
}

export function getIncidentStatistics() {
  return request.get<IncidentStatistics>('/incidents/statistics')
}

// =====================================================
// 医德医风
// =====================================================

export interface Virtue {
  id: number
  physician_id: number
  physician_name: string
  physician_code: string
  dept_id: number
  dept_name: string
  event_type: string
  event_type_name: string
  event_date: string
  description: string
  file_path: string
  reported_by: number
  created_at: string
}

/** 创建医德医风记录响应 */
export interface VirtueCreated {
  virtue_id: number
  event_type: string
}

export function getVirtues(params: {
  dept_id?: number
  event_type?: string
  start_date?: string
  end_date?: string
  page?: number
  page_size?: number
}) {
  return request.get<PageDetail<Virtue>>('/virtues', { params })
}

export function createVirtue(data: {
  physician_id: number
  dept_id?: number
  event_type: string
  event_date: string
  description?: string
  file_path?: string
}) {
  return request.post<VirtueCreated>('/virtues', data)
}

export function getVirtue(virtueId: number) {
  return request.get<Virtue>(`/virtues/${virtueId}`)
}

export function deleteVirtue(virtueId: number) {
  return request.delete<void>(`/virtues/${virtueId}`)
}

// =====================================================
// 质量分析（第5轮新增）
// =====================================================

export interface QualityIndicator {
  id: number
  indicator_code: string
  indicator_name: string
  category: string
  category_name: string
  formula: string
  data_source: string
  target_value: number | null
  threshold_low: number | null
  threshold_high: number | null
  unit: string
  refresh_cycle: string
  is_active: number
  created_at: string
  updated_at: string
}

export interface QualityDataItem {
  id: number
  indicator_code: string
  indicator_name: string
  category: string
  category_name: string
  dept_id: number | null
  dept_name: string
  period_start: string
  period_end: string
  value: number
  unit: string
  target_value: number | null
  threshold_low: number | null
  threshold_high: number | null
  source_note: string
  created_at: string
}

export interface QualityTrendPoint {
  month: string
  avg_value: number
  max_value: number
  min_value: number
}

export interface QualityDeptItem {
  indicator_code: string
  indicator_name: string
  category: string
  category_name: string
  dept_id: number | null
  dept_name: string
  period_start: string
  period_end: string
  value: number
  unit: string
  target_value: number | null
  threshold_low: number | null
  threshold_high: number | null
  status: string
}

/** 质量趋势响应（GET /quality/trends） */
export interface QualityTrendResult {
  indicator_code: string | null
  indicator_name: string
  unit: string
  target_value: number | null
  threshold_low: number | null
  threshold_high: number | null
  points: QualityTrendPoint[]
}

/** 质量数据录入响应 */
export interface QualityDataCreated {
  data_id: number
  indicator_code: string
}

/** 科室汇总响应（GET /quality/dept-summary） */
export interface QualityDeptSummary {
  items: QualityDeptItem[]
  total: number
}

export function listQualityIndicators(params?: { category?: string; is_active?: number }) {
  return request.get<QualityIndicator[]>('/quality/indicators', { params })
}

export function listQualityData(params?: {
  indicator_code?: string
  dept_id?: number
  start_date?: string
  end_date?: string
  page?: number
  page_size?: number
}) {
  return request.get<QualityDataItem[]>('/quality/data', { params })
}

export function createQualityData(data: {
  indicator_code: string
  dept_id?: number | null
  period_start: string
  period_end: string
  value: number
  unit?: string
  source_note?: string
}) {
  return request.post<QualityDataCreated>('/quality/data', data)
}

export function getQualityTrends(params: {
  indicator_code: string
  dept_id?: number | null
  months?: number
}) {
  return request.get<QualityTrendResult>('/quality/trends', { params })
}

export function getQualityDeptSummary(params?: {
  indicator_code?: string
  dept_id?: number
}) {
  return request.get<QualityDeptSummary>('/quality/dept-summary', { params })
}
