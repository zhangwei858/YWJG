/**
 * 制度文档 API
 * 对应设计稿第4轮 §三 制度文档 API
 */
import request from '@/utils/request'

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

/** 制度列表 */
export function getPolicies(params: PolicyQuery) {
  return request.get('/policies', { params })
}

/** 发布制度 */
export function createPolicy(data: PolicyFormData) {
  return request.post('/policies', data)
}

/** 制度详情 */
export function getPolicy(id: number) {
  return request.get(`/policies/${id}`)
}

/** 更新制度 */
export function updatePolicy(id: number, data: PolicyFormData) {
  return request.put(`/policies/${id}`, data)
}

/** 撤回制度 */
export function revokePolicy(id: number) {
  return request.delete(`/policies/${id}`)
}
