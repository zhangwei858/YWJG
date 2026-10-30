/**
 * 质量分析模块 API（质量看板 QualityDashboard）
 */
import request from '@/utils/request'

// =====================================================
// 质量分析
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

export function listQualityIndicators(params?: { category?: string; is_active?: number }) {
  return request.get('/quality/indicators', { params })
}

export function listQualityData(params?: {
  indicator_code?: string
  dept_id?: number
  start_date?: string
  end_date?: string
}) {
  return request.get('/quality/data', { params })
}

export interface QualityTrendResult {
  indicator_code: string
  indicator_name: string
  unit: string
  target_value: number | null
  threshold_low: number | null
  threshold_high: number | null
  points: QualityTrendPoint[]
}

export function getQualityTrends(params: {
  indicator_code: string
  dept_id?: number | null
  months?: number
}): Promise<QualityTrendResult> {
  return request.get<QualityTrendResult>('/quality/trends', { params })
}

export function getQualityDeptSummary(params?: {
  indicator_code?: string
  dept_id?: number
}) {
  return request.get('/quality/dept-summary', { params })
}
