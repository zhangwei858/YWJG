/**
 * 新技术准入 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

export interface NewTechCreateData {
  tech_name: string
  tech_category?: string
  applicant_id: number
  apply_dept_id: number
  application: string
  risk_assessment?: string
  literature_ref?: string
  expected_benefit?: string
}

export interface NewTechUpdateData {
  status: number
  committee_id?: number
  approved_by?: number
  approval_remark?: string
}

export interface NewTechQuery {
  page?: number
  page_size?: number
  status?: number
  tech_name?: string
  dept_id?: number
}

export interface NewTechItem {
  id: number
  apply_no: string
  tech_name: string
  tech_category: string
  applicant_name: string
  apply_dept_name: string
  status: number
  status_name: string
  created_at: string
  approved_at: string | null
}

export interface NewTechDetail extends NewTechItem {
  applicant_id: number
  apply_dept_id: number
  application: string
  risk_assessment: string
  literature_ref: string
  expected_benefit: string
  approval_remark: string
  approved_by_name: string
}

export const STATUS_MAP: Record<number, { label: string; type: 'info' | 'warning' | 'primary' | 'success' | 'danger' }> = {
  0: { label: '待立项', type: 'info' },
  1: { label: '委员会审批中', type: 'warning' },
  2: { label: '已通过', type: 'success' },
  3: { label: '已拒绝', type: 'danger' },
  4: { label: '考察期', type: 'primary' },
  5: { label: '已评定', type: 'success' },
  6: { label: '已撤销', type: 'danger' },
}

/** 新技术创建结果 */
export interface NewTechCreateResult {
  id: number
  apply_no: string
  status: number
  status_name: string
}

/** 新技术状态更新结果 */
export interface NewTechStatusResult {
  id: number
  status: number
  status_name: string
}

export function getNewTechs(params: NewTechQuery): Promise<PageResult<NewTechItem>> {
  return request.get<PageResult<NewTechItem>>('/new-tech', { params })
}

export function getNewTech(id: number): Promise<NewTechDetail> {
  return request.get<NewTechDetail>(`/new-tech/${id}`)
}

export function createNewTech(data: NewTechCreateData): Promise<NewTechCreateResult> {
  return request.post<NewTechCreateResult>('/new-tech', data)
}

export function updateNewTech(id: number, data: NewTechUpdateData): Promise<NewTechStatusResult> {
  return request.put<NewTechStatusResult>(`/new-tech/${id}`, data)
}
