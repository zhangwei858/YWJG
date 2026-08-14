/**
 * 新技术准入 API
 */
import request from '@/utils/request'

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

export function getNewTechs(params: NewTechQuery) {
  return request.get('/new-tech', { params })
}

export function getNewTech(id: number) {
  return request.get(`/new-tech/${id}`)
}

export function createNewTech(data: NewTechCreateData) {
  return request.post('/new-tech', data)
}

export function updateNewTech(id: number, data: NewTechUpdateData) {
  return request.put(`/new-tech/${id}`, data)
}
