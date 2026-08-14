/**
 * 病案首页质控模块 API
 * 融合 hospital-quality-platform 的 homepage-qc 模块
 */
import request from '@/utils/request'

export interface HomepageQCStats {
  overall: {
    total: number
    avg_score: number
    grade_a: number
    grade_b: number
    grade_c: number
    total_defects: number
  }
  dept_stats: Array<{
    dept_id: number
    dept_name: string
    total: number
    avg_score: number
    grade_a: number
    defects: number
  }>
  type_stats: Array<{
    qc_type: string
    count: number
    avg_score: number
    defects: number
  }>
}

export interface HomepageQCCase {
  id: number
  patient_name: string
  record_id: string
  dept_name: string
  qc_type: string
  score: number
  status: string
  defect_count: number
  defects: string | null
  checker: string | null
  check_date: string
}

export interface HomepageQCCasesResult {
  total: number
  page: number
  page_size: number
  data: HomepageQCCase[]
}

/** 获取首页质控统计 */
export function getHomepageQCStats(params?: { dept_id?: number }) {
  return request.get<HomepageQCStats>('/homepage-qc/stats', { params })
}

/** 获取首页质控病例分页列表 */
export function getHomepageQCCases(params: {
  page?: number
  page_size?: number
  dept_id?: number
  qc_type?: string
  status?: string
  keyword?: string
  sort_field?: string
  sort_order?: string
}) {
  return request.get<HomepageQCCasesResult>('/homepage-qc/cases', { params })
}
