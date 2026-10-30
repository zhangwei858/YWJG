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

/** 创建科室入参（后端 DepartmentCreate） */
export interface DepartmentCreatePayload {
  dept_code: string
  dept_name: string
  parent_id?: number | null
  category?: string
  sort_order?: number
  contact_phone?: string
  contact_person?: string
  status?: number
}

/** 更新科室入参（后端 DepartmentUpdate，全可选） */
export interface DepartmentUpdatePayload {
  dept_name?: string
  parent_id?: number | null
  category?: string
  sort_order?: number
  contact_phone?: string
  contact_person?: string
  status?: number
}

/** 科室医师统计（GET /departments/summary） */
export interface DepartmentSummary {
  dept_id: number
  dept_code: string
  dept_name: string
  active_physician_count: number
  director_count: number
  attending_count: number
  resident_count: number
}

/** 科室医师（GET /departments/{id}/physicians） */
export interface DepartmentPhysician {
  id: number
  physician_code: string
  practitioner_no: string
  name: string
  gender: string
  title_code: string | null
  title_name: string | null
  practice_scope: string | null
  status: number
  hire_date: string | null
}

export function listDepartmentsTree(): Promise<DepartmentTreeNode[]> {
  return request.get<DepartmentTreeNode[]>('/departments')
}

export function listDepartmentsFlat(): Promise<Department[]> {
  return request.get<Department[]>('/departments/flat')
}

export function getDepartmentSummary(): Promise<DepartmentSummary[]> {
  return request.get<DepartmentSummary[]>('/departments/summary')
}

export function createDepartment(data: DepartmentCreatePayload): Promise<Department> {
  return request.post<Department>('/departments', data)
}

export function updateDepartment(id: number, data: DepartmentUpdatePayload): Promise<Department> {
  return request.put<Department>(`/departments/${id}`, data)
}

export function deleteDepartment(id: number): Promise<void> {
  return request.delete<void>(`/departments/${id}`)
}

export function listDepartmentPhysicians(id: number): Promise<DepartmentPhysician[]> {
  return request.get<DepartmentPhysician[]>(`/departments/${id}/physicians`)
}
