/**
 * 审计日志 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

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

/** 审计日志查询参数（后端 audit_service.list_audit_logs 入参对齐） */
export interface AuditLogParams {
  page?: number
  page_size?: number
  user_id?: number
  user_name?: string
  module?: string
  action?: string
  start_date?: string
  end_date?: string
}

export function getAuditLogs(params?: AuditLogParams): Promise<PageResult<AuditLog>> {
  return request.get<PageResult<AuditLog>>('/audit-logs', { params })
}
