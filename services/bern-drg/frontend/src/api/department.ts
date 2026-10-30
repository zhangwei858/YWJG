/**
 * 科室管理 API
 */
import request from '@/utils/request'

export interface Department {
  id: number
  dept_code: string
  dept_name: string
  parent_id: number | null
  category: string
  sort_order: number
  status: number
}

export function listDepartmentsFlat(): Promise<Department[]> {
  return request.get<Department[]>('/departments')
}

export function listDepartmentsTree(): Promise<Department[]> {
  return request.get<Department[]>('/departments/tree')
}
