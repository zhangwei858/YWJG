/**
 * 指标监控中心 API
 */
import request from '@/utils/request'

// =====================================================
// 指标配置
// =====================================================
export interface MetricConfig {
  id: number
  metric_code: string
  metric_name: string
  category: string
  category_name: string
  unit: string
  /** 越高越好/越低越好/适中；库里未配置时后端按编码推断后返回 */
  direction: string
  target_value: number | null
  warning_low: number | null
  warning_high: number | null
  weight: number
  refresh_cycle: string
  is_active: number
  sort_order: number
  definition: string
  calculation_formula: string
  data_source: string
  created_at: string | null
  updated_at: string | null
}

export interface MetricCreateReq {
  metric_code: string
  metric_name: string
  category: string
  unit: string
  direction: string
  description?: string
  data_source?: string
}

export interface MetricUpdateReq {
  metric_name?: string
  category?: string
  unit?: string
  direction?: string
  description?: string
  data_source?: string
  is_active?: number
}

export function listMetricConfigs(params?: { category?: string }) {
  return request.get<MetricConfig[]>('/metrics/config', { params })
}

export function createMetricConfig(data: MetricCreateReq) {
  return request.post('/metrics/config', data)
}

export function updateMetricConfig(code: string, data: MetricUpdateReq) {
  return request.put(`/metrics/config/${code}`, data)
}

// =====================================================
// 指标数据
// =====================================================
export interface MetricDataItem {
  id: number
  metric_code: string
  metric_name: string
  category: string
  category_name: string
  dept_id: number | null
  dept_name: string
  report_period: string
  actual_value: number | null
  baseline_value: number | null
  compare_result: number
  data_source: string
  remark: string
  created_at: string | null
}

export interface MetricDataListResult {
  items: MetricDataItem[]
  total: number
  page: number
  page_size: number
}

export interface MetricDataCreateReq {
  metric_code: string
  dept_id?: number | null
  period_start: string
  period_end: string
  value: number
  source?: string
  remark?: string
}

export function listMetricData(params?: {
  metric_code?: string
  dept_id?: number
  category?: string
  page?: number
  page_size?: number
}) {
  return request.get<MetricDataListResult>('/metrics/data', { params })
}

export function createMetricData(data: MetricDataCreateReq) {
  return request.post('/metrics/data', data)
}

export function deleteMetricData(dataId: number) {
  return request.delete(`/metrics/data/${dataId}`)
}

// =====================================================
// 指标目标
// =====================================================
export interface MetricTarget {
  id: number
  metric_code: string
  metric_name: string
  dept_id: number | null
  dept_name: string
  target_year: number
  target_value: number
  passing_threshold: number | null
  excellent_threshold: number | null
  created_at: string | null
}

export interface MetricTargetCreateReq {
  metric_code: string
  dept_id?: number | null
  year: number
  target_value: number
  warning_low?: number | null
  warning_high?: number | null
  is_national?: boolean
}

export function listMetricTargets(params?: { metric_code?: string; dept_id?: number }) {
  return request.get<MetricTarget[]>('/metrics/targets', { params })
}

export function createMetricTarget(data: MetricTargetCreateReq) {
  return request.post('/metrics/targets', data)
}

export function deleteMetricTarget(targetId: number) {
  return request.delete(`/metrics/targets/${targetId}`)
}

// =====================================================
// 看板
// =====================================================
export interface DashboardItem {
  metric_id: number
  metric_code: string
  metric_name: string
  category: string
  category_name: string
  unit: string
  actual_value: number | null
  target_value: number | null
  passing_threshold: number | null
  excellent_threshold: number | null
  report_period: string | null
  direction: string
  status: string
  status_text: string
}

export interface DashboardResult {
  dept_id: number | null
  dept_name: string
  total_metrics: number
  compliant_count: number
  warning_count: number
  noncompliant_count: number
  items: DashboardItem[]
}

export function getDashboard(dept_id?: number) {
  return request.get<DashboardResult>('/metrics/dashboard', { params: dept_id ? { dept_id } : undefined })
}
