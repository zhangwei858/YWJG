/**
 * 科室 API（uaca-pre 侧）
 *
 * UACA-027：本服务后端只提供只读 tree/flat（科室主数据的维护归 administration
 * 8004，见 services/administration/backend/src/api/v1/departments.py）。
 * 原 summary/CRUD/physicians 五个声明在本服务恒 404 且无任何页面调用，已删除。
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
