/**
 * SSO 单点登录初始化（共享模块）
 * 通过 postMessage 从门户窗口接收 token（安全，不经过 URL）
 *
 * 安全说明：本模块不持有任何登录凭据。无 token 时由路由守卫等待门户
 * 注入，超时则进入登录页（凭据只存在于用户输入/门户会话中）。
 */

/** 路由守卫等待门户注入 token 的窗口期（毫秒） */
export const SSO_WAIT_MS = 2000

/** 由门户 window.open 打开的窗口：冷加载慢，等待窗口放宽 */
export const SSO_WAIT_FROM_PORTAL_MS = 5000

/**
 * 丢弃本地可能残缺的 token，等待门户重发 SSO_AUTH（门户每 500ms 重发）。
 * 供路由守卫在 /auth/me 竞态失败后重试使用，避免闪现登录页。
 */
export async function waitForSsoRefresh(): Promise<boolean> {
  clearSSOToken()
  return waitForSsoToken(SSO_WAIT_FROM_PORTAL_MS)
}

/** 已被后端否决的 token（/auth/me 401 且 refresh 失败）标记名单（见下） */
const rejectedTokens = new Set<string>()

/** 标记某 token 已被后端否决，后续同值 SSO 注入将被忽略 */
export function markTokenRejected(token: string): void {
  if (token) rejectedTokens.add(token)
}

/** 本应用是否为子服务（由 setupChildGuards 标记），决定 401 兜底去向 */
let childApp = false

export function markChildApp(): void {
  childApp = true
}

export function isChildApp(): boolean {
  return childApp
}

/**
 * 跳转门户登录页（子服务无独立登录页，门户是唯一登录入口）。
 * - 生产网关部署（BASE_URL 为子路径如 /admin/）：门户与子服务同源，门户在根路径
 * - 开发（独立端口）：走 VITE_PORTAL_URL，默认 http://localhost:3001
 */
export function redirectToPortalLogin(redirectHref?: string): void {
  const gateway = (import.meta.env.BASE_URL || '/') !== '/'
  const portal = gateway
    ? window.location.origin
    : (import.meta.env.VITE_PORTAL_URL || 'http://localhost:3001')
  const redirect = encodeURIComponent(redirectHref || window.location.href)
  window.location.replace(`${portal}/login?redirect=${redirect}`)
}

export function initSSOLogin(): void {
  // 监听门户 postMessage 注入 token
  window.addEventListener('message', (event: MessageEvent) => {
    if (event.data && event.data.type === 'SSO_AUTH') {
      const { token, refresh_token, username, real_name } = event.data
      if (token) {
        // 已否决的 token 直接忽略（阻断无效 token 循环注入；门户刷新出新值后自动恢复接收）
        if (rejectedTokens.has(token)) return
        localStorage.setItem('access_token', token)
        if (refresh_token) {
          localStorage.setItem('refresh_token', refresh_token)
        }
        if (username) localStorage.setItem('sso_username', username)
        if (real_name) localStorage.setItem('sso_real_name', real_name)
        // 路由守卫的 waitForSsoToken 轮询检测到 token 后自动放行，无需在此跳转
      }
    }
  })
}

/**
 * 等待门户 postMessage 注入 token（供路由守卫使用）：
 * 若本地已有 token 则立即返回 true；否则等待窗口期，到期返回 false。
 */
export function waitForSsoToken(timeoutMs: number = SSO_WAIT_MS): Promise<boolean> {
  if (localStorage.getItem('access_token')) return Promise.resolve(true)
  return new Promise((resolve) => {
    const startedAt = Date.now()
    const timer = setInterval(() => {
      if (localStorage.getItem('access_token')) {
        clearInterval(timer)
        resolve(true)
      } else if (Date.now() - startedAt >= timeoutMs) {
        clearInterval(timer)
        resolve(false)
      }
    }, 150)
  })
}

export function clearSSOToken(): void {
  localStorage.removeItem('access_token')
  localStorage.removeItem('refresh_token')
  localStorage.removeItem('sso_username')
  localStorage.removeItem('sso_real_name')
}
