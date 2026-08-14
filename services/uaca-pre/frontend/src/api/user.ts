/**
 * 用户 API
 */
import request from '@/utils/request'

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

export function listUsers(params: any): Promise<any> {
  return request.get('/users', { params }) as any
}

export function createUser(data: any): Promise<User> {
  return request.post('/users', data) as any
}

export function getUser(id: number): Promise<User> {
  return request.get(`/users/${id}`) as any
}

export function updateUser(id: number, data: any): Promise<User> {
  return request.put(`/users/${id}`, data) as any
}

export function changeUserStatus(id: number, status: number): Promise<void> {
  return request.patch(`/users/${id}/status`, { status }) as any
}

export function deleteUser(id: number): Promise<void> {
  return request.delete(`/users/${id}`) as any
}
