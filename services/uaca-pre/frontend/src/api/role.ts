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
