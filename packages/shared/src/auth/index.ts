/**
 * 认证状态管理（共享模块）
 *
 * createAuthStore(apiBase) 创建各服务的 auth store：
 * 内部用共享 createRequest 实例调用 /auth/* 接口，
 * 含 refresh token 轮换保存逻辑（后端轮换后旧 token 立即作废）。
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { createRequest } from '../request'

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

export function createAuthStore(apiBase: string) {
  const { request } = createRequest(apiBase)

  const loginApi = (data: LoginParams): Promise<LoginResult> =>
    request.post('/auth/login', data) as any
  const logoutApi = (refreshToken: string): Promise<void> =>
    request.post('/auth/logout', { refresh_token: refreshToken }) as any
  const refreshApi = (refreshToken: string): Promise<{ access_token: string; refresh_token: string; expires_in: number }> =>
    request.post('/auth/refresh', { refresh_token: refreshToken }) as any
  const meApi = (): Promise<UserInfo> =>
    request.get('/auth/me') as any

  return defineStore('auth', () => {
    const token = ref<string>(localStorage.getItem('access_token') || '')
    const refreshToken = ref<string>(localStorage.getItem('refresh_token') || '')
    const user = ref<UserInfo | null>(null)
    const refreshing = ref(false)

    const isLoggedIn = computed(() => !!token.value)
    const permissions = computed(() => new Set(user.value?.permissions || []))
    const is_admin = computed(() => user.value?.role_code === 'admin')

    function hasPerm(code: string): boolean {
      if (is_admin.value) return true
      return permissions.value.has(code)
    }

    async function login(params: LoginParams): Promise<void> {
      const result = await loginApi(params)
      token.value = result.access_token
      refreshToken.value = result.refresh_token
      user.value = result.user
      localStorage.setItem('access_token', result.access_token)
      localStorage.setItem('refresh_token', result.refresh_token)
    }

    /** 用 refresh_token 刷新 access_token（后端轮换：保存新 refresh_token） */
    async function tryRefresh(): Promise<boolean> {
      if (!refreshToken.value || refreshing.value) return false
      refreshing.value = true
      try {
        const result = await refreshApi(refreshToken.value)
        token.value = result.access_token
        if (result.refresh_token) {
          refreshToken.value = result.refresh_token
          localStorage.setItem('refresh_token', result.refresh_token)
        }
        localStorage.setItem('access_token', result.access_token)
        return true
      } catch {
        return false
      } finally {
        refreshing.value = false
      }
    }

    async function fetchCurrentUser(): Promise<void> {
      if (!token.value) return
      try {
        user.value = await meApi()
      } catch (e: any) {
        // token 失效：尝试刷新
        const refreshed = await tryRefresh()
        if (!refreshed) {
          reset()
          return
        }
        // 刷新成功后重试获取用户信息
        try {
          user.value = await meApi()
        } catch {
          reset()
        }
      }
    }

    async function logout(): Promise<void> {
      try {
        if (refreshToken.value) {
          await logoutApi(refreshToken.value)
        }
      } finally {
        reset()
      }
    }

    function reset(): void {
      token.value = ''
      refreshToken.value = ''
      user.value = null
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
    }

    return {
      token,
      refreshToken,
      user,
      isLoggedIn,
      permissions,
      is_admin,
      hasPerm,
      login,
      fetchCurrentUser,
      logout,
      reset,
    }
  })
}
