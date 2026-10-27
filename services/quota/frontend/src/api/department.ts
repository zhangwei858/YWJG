/**
 * 科室 API
 */
import request from '@/utils/request'

export interface Department {
  id: number
  dept_code: string
  dept_name: string
  parent_id: number | null
  category: string
  sort_order: number
  contact_phone?: string
  contact_person?: string
  status: number
  created_at?: string
  updated_at?: string
}

export interface DepartmentTreeNode extends Department {
  children: DepartmentTreeNode[]
  physician_count: number
}

export function listDepartmentsTree(): Promise<DepartmentTreeNode[]> {
  return request.get('/departments') as any
}

export function listDepartmentsFlat(): Promise<Department[]> {
  return request.get('/departments/flat') as any
}

export function getDepartmentSummary(): Promise<any[]> {
  return request.get('/departments/summary') as any
}

// 写操作（创建/更新/删除）归 administration 的 /api/v1/admin/departments，
// quota 只读（INFRA-019 / 约定 2.4 V-1）。

export function listDepartmentPhysicians(id: number): Promise<any[]> {
  return request.get(`/departments/${id}/physicians`) as any
}
