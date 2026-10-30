/**
 * 质量安全模块 API（质量分析 + 督导检查 + 不良事件 + 医德医风）
 */
import request from '@/utils/request'
import type { PageResult } from './types'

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

/** 督导计划创建参数（对应后端 SupervisionPlanCreate） */
export interface SupervisionPlanCreateData {
  plan_name: string
  check_type: string
  frequency?: string
  start_date: string
  end_date?: string | null
  target_dept_ids?: number[]
  inspector_ids?: number[]
}

/** 督导记录查询参数（对应后端 SupervisionRecordQuery） */
export interface SupervisionRecordQuery {
  page?: number
  page_size?: number
  plan_id?: number
  dept_id?: number
  check_type?: string
  status?: number
  start_date?: string
  end_date?: string
}

/** 督导计划创建结果 */
export interface SupervisionPlanCreateResult {
  plan_id: number
  plan_name: string
}

/** 督导记录状态变更结果 */
export interface SupervisionStatusResult {
  record_id: number
  status: number
  status_name: string
}

export function getSupervisionPlans(): Promise<SupervisionPlan[]> {
  return request.get<SupervisionPlan[]>('/supervisions/plans')
}

export function createSupervisionPlan(data: SupervisionPlanCreateData): Promise<SupervisionPlanCreateResult> {
  return request.post<SupervisionPlanCreateResult>('/supervisions/plans', data)
}

export function toggleSupervisionPlan(planId: number, status: number): Promise<void> {
  return request.patch<void>(`/supervisions/plans/${planId}/toggle`, null, {
    params: { status },
  })
}

export function getSupervisionRecords(params: SupervisionRecordQuery): Promise<PageResult<SupervisionRecord>> {
  return request.get<PageResult<SupervisionRecord>>('/supervisions/records', { params })
}

export function executeSupervisionRecord(recordId: number, data: {
  result: number
  issue_desc?: string
  rectification_deadline?: string
}): Promise<SupervisionStatusResult> {
  return request.post<SupervisionStatusResult>(`/supervisions/records/${recordId}/execute`, data)
}

export function submitRectification(recordId: number, data: {
  rectification_result: string
  rectification_file?: string
}): Promise<SupervisionStatusResult> {
  return request.post<SupervisionStatusResult>(`/supervisions/records/${recordId}/rectification`, data)
}

export function verifyRectification(recordId: number, data: { passed: boolean }): Promise<SupervisionStatusResult> {
  return request.post<SupervisionStatusResult>(`/supervisions/records/${recordId}/verify`, data)
}

export function getMySupervisionTasks(): Promise<SupervisionRecord[]> {
  return request.get<SupervisionRecord[]>('/supervisions/my-tasks')
}

export function getPendingRectifications(): Promise<SupervisionRecord[]> {
  return request.get<SupervisionRecord[]>('/supervisions/pending')
}

export function getSupervisionStatistics(): Promise<SupervisionStatistics> {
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

/** 不良事件上报参数（对应后端 IncidentReport） */
export interface IncidentReportData {
  physician_id?: number
  dept_id: number
  incident_type: string
  incident_level: number
  occur_time: string
  description: string
  patient_influence?: string
  immediate_measure?: string
  is_anonymous: number
}

/** 不良事件查询参数（对应后端 IncidentQuery） */
export interface IncidentQuery {
  page?: number
  page_size?: number
  dept_id?: number
  incident_type?: string
  incident_level?: number
  status?: number
  start_date?: string
  end_date?: string
  keyword?: string
}

/** 不良事件上报结果 */
export interface IncidentReportResult {
  incident_id: number
  report_no: string
  status: number
  status_name: string
}

/** 不良事件状态变更结果 */
export interface IncidentStatusResult {
  incident_id: number
  status: number
  status_name: string
}

export function getIncidents(params: IncidentQuery): Promise<PageResult<Incident>> {
  return request.get<PageResult<Incident>>('/incidents', { params })
}

export function reportIncident(data: IncidentReportData): Promise<IncidentReportResult> {
  return request.post<IncidentReportResult>('/incidents/report', data)
}

export function getIncident(incidentId: number): Promise<Incident> {
  return request.get<Incident>(`/incidents/${incidentId}`)
}

export function investigateIncident(incidentId: number, data: {
  investigator_id?: number
  investigation_result?: string
  root_cause?: string
}): Promise<IncidentStatusResult> {
  return request.post<IncidentStatusResult>(`/incidents/${incidentId}/investigate`, data)
}

export function dispatchIncident(incidentId: number, data: { rectification_plan?: string }): Promise<IncidentStatusResult> {
  return request.post<IncidentStatusResult>(`/incidents/${incidentId}/dispatch`, data)
}

export function rectifyIncident(incidentId: number, data: { rectification_plan: string }): Promise<IncidentStatusResult> {
  return request.post<IncidentStatusResult>(`/incidents/${incidentId}/rectify`, data)
}

export function getMyReports(): Promise<Incident[]> {
  return request.get<Incident[]>('/incidents/my-reports')
}

export function getIncidentStatistics(): Promise<IncidentStatistics> {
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

/** 医德医风查询参数（对应后端 VirtueQuery） */
export interface VirtueQuery {
  page?: number
  page_size?: number
  physician_id?: number
  dept_id?: number
  event_type?: string
  start_date?: string
  end_date?: string
}

export function getVirtues(params: VirtueQuery): Promise<PageResult<Virtue>> {
  return request.get<PageResult<Virtue>>('/virtues', { params })
}

export function createVirtue(data: {
  physician_id: number
  dept_id?: number
  event_type: string
  event_date: string
  description?: string
  file_path?: string
}): Promise<{ id: number }> {
  return request.post<{ id: number }>('/virtues', data)
}

export function getVirtue(virtueId: number): Promise<Virtue> {
  return request.get<Virtue>(`/virtues/${virtueId}`)
}

export function deleteVirtue(virtueId: number): Promise<void> {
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

export function listQualityIndicators(params?: { category?: string; is_active?: number }): Promise<QualityIndicator[]> {
  return request.get<QualityIndicator[]>('/quality/indicators', { params })
}

export function listQualityData(params?: {
  indicator_code?: string
  dept_id?: number
  start_date?: string
  end_date?: string
}): Promise<QualityDataItem[]> {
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
}): Promise<{ id: number }> {
  return request.post<{ id: number }>('/quality/data', data)
}

export function getQualityTrends(params: {
  indicator_code: string
  dept_id?: number | null
  months?: number
}): Promise<QualityTrendPoint[]> {
  return request.get<QualityTrendPoint[]>('/quality/trends', { params })
}

export function getQualityDeptSummary(params?: {
  indicator_code?: string
  dept_id?: number
}): Promise<QualityDeptItem[]> {
  return request.get<QualityDeptItem[]>('/quality/dept-summary', { params })
}
