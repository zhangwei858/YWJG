/**
 * 用户 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

export interface User {
  id: number
  username: string
  real_name: string
  role_id: number
  role_code?: string
  role_name?: string
  dept_id?: number
  dept_name?: string
  phone?: string
  email?: string
  status: number
  last_login_at?: string
  password_expired_at?: string
  created_at?: string
}

/** 用户列表查询参数 */
export interface UserListParams {
  page?: number
  page_size?: number
  keyword?: string
  role_id?: number
  status?: number
}

/**
 * 创建/更新用户载荷（对应后端 UserCreate/UserUpdate，编辑为部分更新故全可选；
 * id 为视图表单对象直传时携带，后端 schema 未声明该字段会忽略，行为不变）
 */
export interface UserPayload {
  id?: number
  username?: string
  password?: string
  real_name?: string
  role_id?: number
  dept_id?: number | null
  phone?: string
  email?: string
  physician_id?: number
  id_card?: string
  org_id?: number
}

export function listUsers(params: UserListParams): Promise<PageResult<User>> {
  return request.get<PageResult<User>>('/users', { params })
}

export function createUser(data: UserPayload): Promise<User> {
  return request.post<User>('/users', data)
}

export function getUser(id: number): Promise<User> {
  return request.get<User>(`/users/${id}`)
}

export function updateUser(id: number, data: UserPayload): Promise<User> {
  return request.put<User>(`/users/${id}`, data)
}

export function changeUserStatus(id: number, status: number): Promise<void> {
  return request.patch<void>(`/users/${id}/status`, { status })
}

export function deleteUser(id: number): Promise<void> {
  return request.delete<void>(`/users/${id}`)
}

/**
 * 修改自己的密码（UACA-P1A：仅登录态即可，后端强制仅本人）。
 * 密码策略错误（长度/复杂度/与旧密码相同等）由后端返回 message，调用方展示。
 */
export function changeMyPassword(id: number, oldPassword: string, newPassword: string): Promise<void> {
  return request.put<void>(`/users/${id}/password`, {
    old_password: oldPassword,
    new_password: newPassword,
  })
}
