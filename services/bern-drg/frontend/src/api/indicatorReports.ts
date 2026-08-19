import request from '@/utils/request'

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
// 注：费用控制/医疗服务报表已整体迁移至 quota 服务（医疗服务分析）。
const BASE = '/indicator-reports'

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
