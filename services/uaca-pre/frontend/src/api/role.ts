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
