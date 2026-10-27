/**
 * 角色 API
 */
import request from '@/utils/request'

export interface Role {
  id: number
  role_code: string
  role_name: string
  description?: string
  is_system: number
  level: number
  user_count?: number
  created_at?: string
}

export function listRoles(): Promise<Role[]> {
  return request.get('/roles') as any
}

export function getRole(id: number): Promise<any> {
  return request.get(`/roles/${id}`) as any
}

/** 全量权限清单（UACA-004/025：权限穿梭框左侧数据源） */
export function listPermissions(): Promise<Array<{ id: number; perm_code: string; perm_name: string; module: string }>> {
  return request.get('/roles/permissions') as any
}

export function updateRolePermissions(id: number, perm_codes: string[]): Promise<void> {
  return request.patch(`/roles/${id}/permissions`, perm_codes) as any
}

/** 新建角色（UACA-025：角色维护闭环） */
export function createRole(data: {
  role_code: string
  role_name: string
  description?: string
  level?: number
}): Promise<{ id: number }> {
  return request.post('/roles', data) as any
}

/** 编辑角色（内置角色后端会拒绝，前端同步禁用入口） */
export function updateRole(
  id: number,
  data: { role_name?: string; description?: string; level?: number },
): Promise<void> {
  return request.put(`/roles/${id}`, data) as any
}

/** 删除角色（内置角色、仍被账号引用的角色由后端拦截） */
export function deleteRole(id: number): Promise<void> {
  return request.delete(`/roles/${id}`) as any
}
