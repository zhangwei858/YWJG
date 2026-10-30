/**
 * 资质授权 API
 * 对应设计稿第2轮 §4 API 端点
 */
import request from '@/utils/request'
import type { PageResult } from './types'

// =====================================================
// 类型定义
// =====================================================

/** 资质类型配置 */
export interface CredentialType {
  id: number
  type_code: string
  type_name: string
  parent_code: string | null
  required_title: string | null
  need_training: number
  training_doc: string | null
  validity_years: number
  auto_expire: number
  sort_order: number
  is_active: number
}

/** 资质记录 */
export interface Credential {
  id: number
  apply_no: string
  physician_id: number
  physician_name: string
  physician_code: string
  dept_name: string
  credential_type: string
  credential_subtype: string
  scope: string
  status: number
  status_name: string
  apply_date: string | null
  effective_date: string | null
  expiry_date: string | null
  approved_by: number | null
  approved_at: string | null
  approve_comment: string
  revoked_reason: string
  revoked_at: string | null
  created_at: string | null
}

/** 待审批项 */
export interface PendingTask {
  id: number
  apply_no: string
  physician_id: number
  physician_name: string
  physician_code: string
  dept_name: string
  credential_type: string
  type_name: string
  scope: string
  apply_date: string | null
}

/** 到期预警项 */
export interface ExpiryAlert {
  credential_id: number
  physician_id: number
  physician_name: string
  physician_code: string
  dept_name: string
  credential_type: string
  credential_subtype: string
  credential_scope: string
  expiry_date: string | null
  effective_date: string | null
  days_remaining: number
  alert_level: number
  alert_level_name: string
}

/** 资质统计 */
export interface CredentialStatistics {
  status_distribution: Record<number, number>
  type_distribution: Array<{ credential_type: string; type_name: string; count: number }>
  expiry_alert_count: number
  total_credentials: number
}

// =====================================================
// API 函数
// =====================================================

/** 资质申请提交结果 */
export interface CredentialApplyResult {
  credential_id: number
  apply_no: string
  status: number
}

/** 资质审批处理结果 */
export interface CredentialApproveResult {
  credential_id: number
  status: number
  approved_by: number
  approved_at: string
  expiry_date: string | null
}

/** 到期预警列表响应 */
export interface ExpiryAlertList {
  items: ExpiryAlert[]
  total: number
}

/** 资质类型列表 */
export function listCredentialTypes(): Promise<CredentialType[]> {
  return request.get<CredentialType[]>('/credentials/types')
}

/** 资质列表（分页） */
export function listCredentials(params: {
  page?: number
  page_size?: number
  physician_id?: number
  credential_type?: string
  status?: number
  keyword?: string
}): Promise<PageResult<Credential>> {
  return request.get<PageResult<Credential>>(
    '/credentials',
    { params },
  )
}

/** 提交资质申请 */
export function applyCredential(data: {
  physician_id: number
  credential_type: string
  credential_subtype?: string
  scope?: string
  apply_reason?: string
}): Promise<CredentialApplyResult> {
  return request.post<CredentialApplyResult>(
    '/credentials/apply',
    data,
  )
}

/** 我的申请记录 */
export function myApplications(): Promise<Credential[]> {
  return request.get<Credential[]>('/credentials/my-applications')
}

/** 我的待审批 */
export function myPendingTasks(): Promise<PendingTask[]> {
  return request.get<PendingTask[]>('/credentials/my-tasks')
}

/** 审批处理 */
export function approveCredential(data: {
  credential_id: number
  action: 'approve' | 'reject'
  comment?: string
}): Promise<CredentialApproveResult> {
  return request.post<CredentialApproveResult>('/credentials/approve', data)
}

/** 到期预警查询 */
export function getExpiryAlerts(alertLevel?: number): Promise<ExpiryAlertList> {
  return request.get<ExpiryAlertList>('/credentials/expiry-alerts', {
    params: alertLevel !== undefined ? { alert_level: alertLevel } : {},
  })
}

/** 撤销资质 */
export function revokeCredential(id: number, reason: string): Promise<void> {
  return request.patch<void>(`/credentials/${id}/revoke`, { reason })
}

/** 批量撤销（离职联动） */
export function batchRevoke(physicianId: number): Promise<{ revoked_count?: number }> {
  return request.post<{ revoked_count?: number }>('/credentials/batch-revoke', {
    physician_id: physicianId,
  })
}

/** 资质统计看板 */
export function getStatistics(): Promise<CredentialStatistics> {
  return request.get<CredentialStatistics>('/credentials/statistics')
}
