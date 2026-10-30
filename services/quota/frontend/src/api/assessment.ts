/**
 * 三级公立医院绩效考核 API
 */
import request from '@/utils/request'

export interface PHIndicator {
  id: number
  dimension: string
  indicator_code: string
  indicator_name: string
  unit: string
  target_value: string
  direction: string
  is_national_monitor: number
  weight: number
  sort_order: number
}

export interface PHScore {
  current_value: number | null
  score: number | null
  max_score: number
  national_avg: number | null
  province_avg: number | null
  rank_national: number | null
  rank_province: number | null
  trend: string | null
  status: string | null
  eval_period: string | null
  data_source: string | null
  remark: string | null
}

export interface PHDimensionStat {
  dimension: string
  total: number
  monitor_count: number
  avg_score: number
  excellent: number
  compliant: number
  need_improve: number
  noncompliant: number
  avg_rank: number
}

export interface PHOverview {
  totalIndicators: number
  monitorCount: number
  avgScore: number
  excellent: number
  compliant: number
  needImprove: number
  noncompliant: number
  rising: number
  declining: number
  avgRankNational: number
  avgRankProvince: number
  top500: number
  top20Province: number
  grade: string
  gradeDesc: string
  dimensions: PHDimensionStat[]
}

export interface PHDimensionGroup {
  dimension: string
  count: number
  monitorCount: number
  avgScore: number
  indicators: PHIndicator[]
}

export interface PHIndicatorsResponse {
  dimensions: PHDimensionGroup[]
  total: number
}

export interface PHIndicatorDetail extends PHIndicator {
  score?: number
  max_score?: number
  current_value?: number
  national_avg?: number
  province_avg?: number
  rank_national?: number
  rank_province?: number
  trend?: string
  status?: string
  eval_period?: string
  data_source?: string
  remark?: string
  /** P1-4：history 为按当前分推演的示例趋势，前端据此展示「示例数据」标签 */
  is_simulated?: boolean
  history?: Array<{ period: string; value: number; rank: number }>
}

export function getPHAssessmentOverview() {
  return request.get<PHOverview>('/ph-assessment/overview')
}

export function getPHAssessmentIndicators(dimension?: string) {
  const params = dimension ? { dimension } : {}
  return request.get<PHIndicatorsResponse>('/ph-assessment/indicators', { params })
}

export function getPHAssessmentIndicator(id: number) {
  return request.get<PHIndicatorDetail>(`/ph-assessment/indicator/${id}`)
}
