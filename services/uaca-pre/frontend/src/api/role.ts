/**
 * 角色 API
 */
import request from '@/utils/request'
import type { MessageResult } from './types'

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

/** 权限项（角色详情 permissions 与全量权限清单共用结构） */
export interface PermissionItem {
  id: number
  perm_code: string
  perm_name: string
  module: string
}

/** 角色详情（后端 GET /roles/{id} 返回：角色基础信息 + 已分配权限） */
export interface RoleDetail extends Role {
  permissions: PermissionItem[]
}

export function listRoles(): Promise<Role[]> {
  return request.get<Role[]>('/roles')
}

export function getRole(id: number): Promise<RoleDetail> {
  return request.get<RoleDetail>(`/roles/${id}`)
}

/** 全量权限清单（UACA-004/025：权限穿梭框左侧数据源） */
export function listPermissions(): Promise<PermissionItem[]> {
  return request.get<PermissionItem[]>('/roles/permissions')
}

export function updateRolePermissions(id: number, perm_codes: string[]): Promise<void> {
  return request.patch<void>(`/roles/${id}/permissions`, perm_codes)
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
