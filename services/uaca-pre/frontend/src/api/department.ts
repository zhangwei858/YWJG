/**
 * 科室 API
 *
 * 2026-10-28 审核清理：移除后端不存在路由的死代码函数
 * （createDepartment / updateDepartment / deleteDepartment /
 *   getDepartmentSummary / listDepartmentPhysicians——后端仅提供
 *   GET /departments（树）与 GET /departments/flat（扁平）两个只读路由，
 *   科室写操作归 administration 服务）。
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
  return request.get<DepartmentTreeNode[]>('/departments')
}

export function listDepartmentsFlat(): Promise<Department[]> {
  return request.get<Department[]>('/departments/flat')
}
