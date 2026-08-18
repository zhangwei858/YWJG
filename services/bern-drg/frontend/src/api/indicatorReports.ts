import request from '@/utils/request'

/** 费用控制指标行 */
export interface IndicatorRow {
  type: string
  name: string
  current_value: number | null
  previous_value: number | null
  same_period_value: number | null
  mom_change: number | null
  benchmark: number | null
}

/** DRG结构报表项 */
export interface DrgStructureItem {
  drg_code: string
  drg_name: string
  weight: number | null
  disease_type: string
  total_weight: number | null
  case_count: number
  avg_los: number | null
  avg_cost: number | null
  risk_level: string
}

// 指标报表接口已迁入 bern-drg 本服务后端（/api/v1/drg/indicator-reports/*），
// request 实例默认前缀即 /api/v1/drg，此处必须用相对路径，禁止写全路径
// （全路径会被拼接成 /api/v1/drg/api/v1/... 导致 404）
const BASE = '/indicator-reports'

/** 费用控制报表 */
export function getCostControlReport(params?: { month_key?: string }) {
  return request.get<{ period: Record<string, string>; total_cases: number; indicators: IndicatorRow[] }>(
    `${BASE}/cost-control`, { params }
  )
}

/** 医疗服务报表 */
export function getMedicalServiceReport(params?: { month_key?: string }) {
  return request.get<{ period: Record<string, string>; total_cases: number; indicators: IndicatorRow[] }>(
    `${BASE}/medical-service`, { params }
  )
}

/** DRG结构报表 */
export function getDrgStructureReport(params: {
  month_key?: string
  status: 'active' | 'inactive'
  page?: number
  page_size?: number
}) {
  return request.get<{ period: string | null; status: string; total: number; items: DrgStructureItem[] }>(
    `${BASE}/drg-structure`, { params }
  )
}

/** 导出 */
export function exportIndicatorReport(params: { report_type: string; month_key?: string }) {
  return request.get<{ total: number; items: Record<string, any>[] }>(
    `${BASE}/export`, { params }
  )
}
