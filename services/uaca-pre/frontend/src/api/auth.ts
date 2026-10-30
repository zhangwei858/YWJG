/**
 * 认证 API
 */
import request from '@/utils/request'

export interface LoginParams {
  username: string
  password: string
}

export interface UserInfo {
  id: number
  username: string
  real_name: string
  role_code: string
  role_name: string
  permissions: string[]
  dept_id: number | null
  dept_name: string | null
  need_change_password: boolean
  // 多机构支持
  org_id: number | null
  org_name: string | null
  org_level: string | null
  org_type: string | null
  org_bed_count: number | null
  org_logo_url: string | null
}

export interface LoginResult {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: UserInfo
}

export function login(data: LoginParams): Promise<LoginResult> {
  return request.post<LoginResult>('/auth/login', data)
}

export function logout(refreshToken: string): Promise<void> {
  return request.post<void>('/auth/logout', { refresh_token: refreshToken })
}

/** 刷新令牌响应（后端轮换：返回新 access_token + 新 refresh_token） */
export interface RefreshResult {
  access_token: string
  refresh_token: string
  expires_in: number
}

export function refreshToken(refreshToken: string): Promise<RefreshResult> {
  return request.post<RefreshResult>('/auth/refresh', { refresh_token: refreshToken })
}

export function getCurrentUser(): Promise<UserInfo> {
  return request.get<UserInfo>('/auth/me')
}

/** 自助修改密码（UACA-012：密码过期时唯一自救路径，后端已免权限码） */
export function changeOwnPassword(userId: number, oldPassword: string, newPassword: string): Promise<void> {
  return request.put(`/users/${userId}/password`, {
    old_password: oldPassword,
    new_password: newPassword,
  }) as any
}
