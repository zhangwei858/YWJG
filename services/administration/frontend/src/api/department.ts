/**
 * 科室 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

export type { PageResult } from './types'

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

/** 科室创建参数（对应后端 DepartmentCreate） */
export interface DepartmentCreateData {
  dept_code: string
  dept_name: string
  parent_id?: number | null
  category?: string
  sort_order?: number
  contact_phone?: string
  contact_person?: string
  status?: number
}

/** 科室更新参数（对应后端 DepartmentUpdate，字段全部可选） */
export interface DepartmentUpdateData {
  dept_name?: string
  parent_id?: number | null
  category?: string
  sort_order?: number
  contact_phone?: string
  contact_person?: string
  status?: number
}

/** 科室医师统计（对应后端 DepartmentPhysicianSummary） */
export interface DepartmentPhysicianSummary {
  dept_id: number
  dept_code: string
  dept_name: string
  active_physician_count: number
  director_count: number
  attending_count: number
  resident_count: number
}

/** 科室在编医师简要信息 */
export interface DepartmentPhysician {
  id: number
  physician_code: string
  practitioner_no: string
  name: string
  gender: number
  title_code?: string | null
  title_name?: string | null
  practice_scope?: string | null
  status: number
  hire_date?: string | null
}

export function listDepartmentsTree(): Promise<DepartmentTreeNode[]> {
  return request.get<DepartmentTreeNode[]>('/departments')
}

export function listDepartmentsFlat(): Promise<Department[]> {
  return request.get<Department[]>('/departments/flat')
}

export function getDepartmentSummary(): Promise<DepartmentPhysicianSummary[]> {
  return request.get<DepartmentPhysicianSummary[]>('/departments/summary')
}

export function createDepartment(data: DepartmentCreateData): Promise<Department> {
  return request.post<Department>('/departments', data)
}

export function updateDepartment(id: number, data: DepartmentUpdateData): Promise<Department> {
  return request.put<Department>(`/departments/${id}`, data)
}

export function deleteDepartment(id: number): Promise<void> {
  return request.delete<void>(`/departments/${id}`)
}

export function listDepartmentPhysicians(id: number): Promise<DepartmentPhysician[]> {
  return request.get<DepartmentPhysician[]>(`/departments/${id}/physicians`)
}
