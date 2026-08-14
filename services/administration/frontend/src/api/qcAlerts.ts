/**
 * 质控预警模块 API
 * 融合 hospital-quality-platform 的 alerts 模块
 */
import request from '@/utils/request'

export interface QcAlert {
  id: number
  level: '红色' | '橙色' | '黄色'
  title: string
  message: string | null
  status: '未处理' | '处理中' | '已关闭'
  handler: string | null
  handled_at: string | null
  created_at: string
  dept_name: string | null
}

export interface QcAlertsResult {
  total: number
  page: number
  page_size: number
  data: QcAlert[]
}

/** 获取预警列表 */
export function getQcAlerts(params: {
  page?: number
  page_size?: number
  level?: string
  status?: string
  dept_id?: number
}) {
  return request.get<QcAlertsResult>('/qc-alerts/alerts', { params })
}

/** 处理预警 */
export function handleQcAlert(alertId: number, data: { handler: string; status: string }) {
  return request.put(`/qc-alerts/alerts/${alertId}/handle`, data)
}
