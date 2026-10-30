/**
 * 制度文档 API
 * 对应设计稿第4轮 §三 制度文档 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

/** 制度列表项 */
export interface Policy {
  id: number
  doc_code: string
  category: string
  title: string
  version: string
  publish_date: string | null
  expire_date: string | null
  is_active: number
  publisher_name: string
  created_at: string
  updated_at: string
}

/** 制度详情 */
export interface PolicyDetail extends Policy {
  content: string
  file_path: string
  publisher_id: number | null
}

/** 制度创建/更新参数 */
export interface PolicyFormData {
  doc_code: string
  category: string
  title: string
  version?: string
  content?: string
  file_path?: string
  publish_date?: string
  expire_date?: string
}

/** 制度查询参数 */
export interface PolicyQuery {
  page?: number
  page_size?: number
  category?: string
  keyword?: string
  is_active?: number
}

/** 制度创建结果 */
export interface PolicyCreateResult {
  policy_id: number
  doc_code: string
}

/** 制度更新结果 */
export interface PolicyUpdateResult {
  policy_id: number
}

/** 制度撤回结果 */
export interface PolicyRevokeResult {
  policy_id: number
  is_active: number
}

/** 制度列表 */
export function getPolicies(params: PolicyQuery): Promise<PageResult<Policy>> {
  return request.get<PageResult<Policy>>('/policies', { params })
}

/** 发布制度 */
export function createPolicy(data: PolicyFormData): Promise<PolicyCreateResult> {
  return request.post<PolicyCreateResult>('/policies', data)
}

/** 制度详情 */
export function getPolicy(id: number): Promise<PolicyDetail> {
  return request.get<PolicyDetail>(`/policies/${id}`)
}

/** 更新制度 */
export function updatePolicy(id: number, data: PolicyFormData): Promise<PolicyUpdateResult> {
  return request.put<PolicyUpdateResult>(`/policies/${id}`, data)
}

/** 撤回制度 */
export function revokePolicy(id: number): Promise<PolicyRevokeResult> {
  return request.delete<PolicyRevokeResult>(`/policies/${id}`)
}
