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
import { bumpTokenEpoch, touchTokenEpoch } from './token-epoch'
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

export interface AuthStoreOptions {
  /**
   * SHR-025：服务端没有 `/auth/login` 时（如 data-front 由统一门户下发 token）
   * 置 false，`login()` 直接给出明确错误，不再打到不存在的端点冒 404。
   */
  enableLocalLogin?: boolean
}

export function createAuthStore(apiBase: string, options: AuthStoreOptions = {}) {
  const { request } = createRequest(apiBase)
  const localLoginEnabled = options.enableLocalLogin !== false

  const loginApi = (data: LoginParams): Promise<LoginResult> =>
    request.post<LoginResult>('/auth/login', data)
  const logoutApi = (refreshToken: string, accessToken: string): Promise<void> =>
    request.post<void>(
      '/auth/logout',
      { refresh_token: refreshToken },
      // 登出请求必须自带 Authorization，不能等拦截器去 localStorage 里捞：
      // 拦截器跑在微任务里，而调用方（门户登出）为了绕开"已登录访问 /login 被弹回 /"
      // 会在同一轮事件循环里先清掉本地凭据。捞不到头，后端就解析不出 access jti，
      // 黑名单写不进去——AT 在剩余有效期内继续可用，登出退化成只清前端。
      { headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {} },
    )
  const refreshApi = (refreshToken: string): Promise<{ access_token: string; refresh_token: string; expires_in: number }> =>
    request.post<{ access_token: string; refresh_token: string; expires_in: number }>('/auth/refresh', { refresh_token: refreshToken })
  const meApi = (): Promise<UserInfo> =>
    request.get<UserInfo>('/auth/me')

  return defineStore('auth', () => {
    // SHR-012：token 只保留一个权威来源——localStorage（拦截器静默刷新、SSO 注入
    // 都只写它）。store 内用 computed 代理读写 localStorage，store 值/本地值永远是
    // 同一份：logout 时拿到的一定是轮换后的当前 RT，tryRefresh 也不会重放旧 RT。
    // 代理必须挂在 tokenEpoch 上：localStorage 不是响应式源，没有依赖的 computed
    // 会永久缓存首次读到的空值——门户写入 token 后 isLoggedIn 仍为 false，
    // 守卫把 / 弹回 /login，登录成功也进不去门户。
    const token = computed<string>({
      get: () => {
        touchTokenEpoch()
        return localStorage.getItem('access_token') || ''
      },
      set: (v) => {
        if (v) localStorage.setItem('access_token', v)
        else localStorage.removeItem('access_token')
        bumpTokenEpoch()
      },
    })
    const refreshToken = computed<string>({
      get: () => {
        touchTokenEpoch()
        return localStorage.getItem('refresh_token') || ''
      },
      set: (v) => {
        if (v) localStorage.setItem('refresh_token', v)
        else localStorage.removeItem('refresh_token')
        bumpTokenEpoch()
      },
    })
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
      if (!localLoginEnabled) {
        throw new Error('当前服务不提供本地账号登录，请从统一门户进入')
      }
      const result = await loginApi(params)
      token.value = result.access_token
      refreshToken.value = result.refresh_token
      user.value = result.user
    }

    /** 用 refresh_token 刷新 access_token（后端轮换：保存新 refresh_token） */
    async function tryRefresh(): Promise<boolean> {
      // SHR-012：刷新前先读 localStorage 的当前 RT——发生过静默刷新后
      // store 里旧值已被轮换，重放它必 401 且会把用户误登出
      const currentRt = localStorage.getItem('refresh_token')
      if (!currentRt || refreshing.value) return false
      refreshing.value = true
      try {
        const result = await refreshApi(currentRt)
        token.value = result.access_token
        if (result.refresh_token) {
          refreshToken.value = result.refresh_token
        }
        return true
      } catch {
        return false
      } finally {
        refreshing.value = false
      }
    }

    /**
     * SHR-027：会话是否还活着由拦截器判定——它只在刷新被**明确否决**时才清 token，
     * 网络/5xx/限流一律保留。store 不得替它清：否则一次后端重启就足以把
     * 已经登录的会话打回登录页。
     */
    function sessionAlive(): boolean {
      return !!localStorage.getItem('access_token') || !!localStorage.getItem('refresh_token')
    }

    async function fetchCurrentUser(): Promise<void> {
      if (!token.value) return
      try {
        user.value = await meApi()
      } catch {
        // token 失效：尝试刷新
        const refreshed = await tryRefresh()
        if (!refreshed) {
          if (sessionAlive()) return // 暂不可用，不是会话死亡：保留登录态
          reset()
          return
        }
        // 刷新成功后重试获取用户信息
        try {
          user.value = await meApi()
        } catch {
          if (sessionAlive()) return
          reset()
        }
      }
    }

    async function logout(): Promise<void> {
      // AT 必须先取走并交给 logoutApi 显式带头：调用方可能在我们拿到响应前就 reset()，
      // 届时 store/localStorage 都空，拦截器再去读就只剩空凭据（RT 在 await 前同步读，不受影响）
      const accessToken = token.value || ''
      try {
        if (refreshToken.value) {
          await logoutApi(refreshToken.value, accessToken)
        }
      } finally {
        reset()
      }
    }

    function reset(): void {
      token.value = ''
      refreshToken.value = ''
      user.value = null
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
