/**
 * 合理用药模块 API
 * 融合 hospital-quality-platform 的 drug-usage 模块
 */
import request from '@/utils/request'

export interface DrugUsageStats {
  drug_category: string
  avg_usage: number
  avg_ddd: number
  total_audit: number
  total_unreasonable: number
  unreasonable_rate: number
}

export interface DrugUsageCase {
  id: number
  drug_category: string
  usage_rate: number
  ddd_value: number
  audit_count: number
  unreasonable_count: number
  record_month: string
  status: string
  dept_name: string
}

export interface DrugUsageCasesResult {
  total: number
  page: number
  page_size: number
  data: DrugUsageCase[]
}

/** 获取用药统计 */
export function getDrugUsageStats(params?: { dept_id?: number; drug_category?: string }) {
  return request.get<DrugUsageStats[]>('/drug-usage/stats', { params })
}

/** 获取用药记录分页列表 */
export function getDrugUsageCases(params: {
  page?: number
  page_size?: number
  dept_id?: number
  drug_category?: string
  month?: string
  sort_field?: string
  sort_order?: string
}) {
  return request.get<DrugUsageCasesResult>('/drug-usage/cases', { params })
}
