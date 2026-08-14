/**
 * 审计日志 API
 */
import request from '@/utils/request'

export interface AuditLog {
  id: number
  user_id: number
  user_name: string
  user_role: string
  module: string
  action: string
  target_type: string
  target_id: number | null
  before_data: Record<string, any>
  after_data: Record<string, any>
  ip_address: string
  user_agent: string
  created_at: string
}

export function getAuditLogs(params?: {
  page?: number
  page_size?: number
  user_id?: number
  module?: string
  action?: string
  start_date?: string
  end_date?: string
}) {
  return request.get('/audit-logs', { params }) as any
}
