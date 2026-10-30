/**
 * 诊断分析 / 入组推理 API（自 quota 服务 运营决策中心 DRG病组分析 迁移）
 * 后端前缀 /api/v1/drg（request 实例默认已携带）
 */
import request from '@/utils/request'

/** 筛选字典 */
export interface AnalyticsFilters {
  departments: Array<{ dept_code: string; dept_name: string; discharges: number }>
  months: string[]
}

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

/** 病组详情（月度 + 科室分布 + 费用构成） */
export interface DiseaseGroupDetail {
  dx_code: string
  dx_name: string
  case_count: number
  avg_los: number | null
  avg_cost: number | null
  death_count: number
  death_rate: number
  surgery_count: number
  dept_count: number
  monthly: Array<{
    month: string
    case_count: number
    avg_los: number | null
    avg_cost: number | null
    death_count: number
  }>
  dept_distribution: Array<{ dept_code: string; dept_name: string; case_count: number }>
  cost_breakdown: Array<{ name: string; value: number | null }>
}

/** 入组推理候选组 */
export interface DrgMatchItem {
  drg_code: string
  drg_name: string
  adrg_code: string
  adrg_name: string
  mdc_code: string
  mdc_name: string
  specialty: string | null
  match_reason: string
}

/** 获取筛选字典（科室 + 月份） */
export function getAnalyticsFilters(params?: { month_start?: string; month_end?: string }) {
  return request.get<AnalyticsFilters>('/analytics-filters', { params })
}

/** DRG 运行统计（全院口径，BERNDRG-021：后端一直有，前端从未调用） */
export interface DrgStatistics {
  case_count: number
  avg_los: number | null
  total_cost: number | null
  avg_cost: number | null
  death_count: number
  mortality_rate: number | null
  surgery_count: number
  surgery_rate: number | null
  day_surgery_count: number
  los_missing: number
  cost_missing: number
}

export function getDrgStatistics(params?: { year?: number; dept_code?: string }) {
  return request.get<{ statistics: DrgStatistics }>('/statistics', { params })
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
  return request.get<{ total: number; items: DiseaseGroupItem[] }>('/disease-groups', { params })
}

/** 获取病组详情 */
export function getDiseaseGroupDetail(dx_code: string) {
  return request.get<DiseaseGroupDetail>(`/disease-groups/${encodeURIComponent(dx_code)}`)
}

/** DRG 入组推理 */
export function getDrgInference(params?: { diagnosis_code?: string; diagnosis_name?: string; limit?: number }) {
  return request.get<{ matched: DrgMatchItem[]; message: string }>('/inference', { params })
}
