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

export function createDepartment(data: any): Promise<Department> {
  return request.post('/departments', data) as any
}

export function updateDepartment(id: number, data: any): Promise<Department> {
  return request.put(`/departments/${id}`, data) as any
}

export function deleteDepartment(id: number): Promise<void> {
  return request.delete(`/departments/${id}`) as any
}

export function listDepartmentPhysicians(id: number): Promise<any[]> {
  return request.get(`/departments/${id}/physicians`) as any
}
