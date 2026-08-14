/**
 * 三级查房模块 API
 * 融合 hospital-quality-platform 的 ward-rounds 模块
 */
import request from '@/utils/request'

export interface WardRoundStats {
  round_level: string
  count: number
  avg_quality: number
  issue_count: number
}

export interface WardRoundCase {
  id: number
  doctor_name: string
  round_level: string
  patient_count: number
  round_date: string
  record_quality: number
  issues: string | null
  status: string
  dept_name: string
}

export interface WardRoundCasesResult {
  total: number
  page: number
  page_size: number
  data: WardRoundCase[]
}

/** 获取查房统计 */
export function getWardRoundStats(params?: { dept_id?: number }) {
  return request.get<WardRoundStats[]>('/ward-rounds/stats', { params })
}

/** 获取查房记录分页列表 */
export function getWardRoundCases(params: {
  page?: number
  page_size?: number
  dept_id?: number
  round_level?: string
  keyword?: string
  sort_field?: string
  sort_order?: string
}) {
  return request.get<WardRoundCasesResult>('/ward-rounds/cases', { params })
}
