export interface LoginRequest {
  username: string
  password: string
}

export interface UserInfo {
  id: number
  username: string
  real_name: string
  role_code: string
  role_name: string
  dept_id?: number
  dept_name?: string
  perms: string[]
  last_login_at?: string
  need_change_password: boolean
}

export interface LoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: UserInfo
}
