/**
 * DRG 病组分析 API
 */
import request from '@/utils/request'

// =====================================================
// 病组分析
// =====================================================

/** 风险等级枚举 */
export const RISK_LEVEL_MAP: Record<number, string> = {
  1: '低风险',
  2: '中风险',
  3: '高风险',
}

export interface GroupAnalysisItem {
  id: number
  drg_code: string
  drg_name: string
  mdc_code: string
  analysis_period: string
  case_count: number
  avg_los: number | null
  avg_cost: number | null
  cost_range_low: number | null
  cost_range_high: number | null
  mortality_count: number
  readmission_count: number
  complication_count: number
  weight_total: number | null
  points_total: number | null
  risk_level: number
  risk_level_name: string
  deviation_rate: number | null
}

export interface GroupAnalysisHistoryPoint {
  period: string
  case_count: number
  avg_los: number | null
  avg_cost: number | null
  mortality_count: number
  weight_total: number | null
}

export interface GroupAnalysisDetail {
  id: number
  drg_code: string
  drg_name: string
  mdc_code: string
  analysis_period: string
  case_count: number
  avg_los: number | null
  avg_cost: number | null
  cost_range_low: number | null
  cost_range_high: number | null
  mortality_count: number
  readmission_count: number
  complication_count: number
  weight_total: number | null
  points_total: number | null
  risk_level: number
  risk_level_name: string
  created_at: string
  updated_at: string
  history: GroupAnalysisHistoryPoint[]
}

export interface GroupAnalysisListResult {
  total: number
  items: GroupAnalysisItem[]
}

export interface GroupAnalysisQueryParams {
  page?: number
  page_size?: number
  dept_id?: number
  period?: string
}

export function getGroupAnalyses(params: GroupAnalysisQueryParams = {}) {
  return request.get<GroupAnalysisListResult>('/groups/analysis', { params })
}

export function getGroupAnalysisDetail(drgCode: string) {
  return request.get<GroupAnalysisDetail>(`/groups/analysis/${drgCode}`)
}
