/**
 * SSO 单点登录初始化（共享模块）
 * 通过 postMessage 从门户窗口接收 token（安全，不经过 URL）
 *
 * 安全说明：本模块不持有任何登录凭据。无 token 时由路由守卫等待门户
 * 注入，超时则进入登录页（凭据只存在于用户输入/门户会话中）。
 */
import { bumpTokenEpoch } from '../auth/token-epoch'
import { TokenRejectList } from './token-reject'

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
// SHR-035：按 token 自身 exp 到期回收 + 容量上限，长开门户不再单调累积
const rejectedTokens = new TokenRejectList()

/** 标记某 token 已被后端否决，后续同值 SSO 注入将被忽略 */
export function markTokenRejected(token: string): void {
  rejectedTokens.add(token)
}

/** 该 token 是否仍在否决期内（顺带清理到期条目） */
export function isTokenRejected(token: string): boolean {
  return rejectedTokens.has(token)
}

/** 否决登记表当前规模（仅供测试与排障观测） */
export function rejectedTokensSize(): number {
  return rejectedTokens.size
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

/**
 * SHR-010：允许向本窗口注入 SSO 凭据的来源（门户）origin 白名单。
 * 默认包含全部本地前端端口与自身 origin（生产网关部署时门户与子应用同源）；
 *-env VITE_SSO_ALLOWED_ORIGINS 可按逗号分隔追加生产/内网门户地址。
 */
export const SSO_ALLOWED_ORIGINS: ReadonlySet<string> = new Set<string>(
  [
    'http://localhost:3001',
    'http://localhost:3002',
    'http://localhost:3003',
    'http://localhost:3004',
    'http://localhost:3005',
    'http://localhost:3006',
    'http://localhost:3007',
    window.location.origin,
    ...(import.meta.env.VITE_SSO_ALLOWED_ORIGINS
      ? String(import.meta.env.VITE_SSO_ALLOWED_ORIGINS)
          .split(',').map((o) => o.trim()).filter(Boolean)
      : []),
  ],
)

/**
 * SHR-010：校验消息来源——origin 必须在门户白名单内，且发送方必须是
 * 打开我们的窗口（opener）或父窗口（同源网关 iframe/gateway 布局）。
 * 阻断任意第三方页面（opener/iframe 引用）伪造 SSO_AUTH 注入攻击者 token。
 * 返回 true 表示通过校验，处理方可以继续消费消息。
 */
export function isTrustedSsoMessage(event: MessageEvent): boolean {
  const originOk = SSO_ALLOWED_ORIGINS.has(event.origin)
  const source = event.source as unknown
  const sourceOk = !!source && (source === window.opener || source === window.parent)
  if (!originOk || !sourceOk) {
    if (import.meta.env.DEV) {
      console.warn('[sso] 已拒绝不可信的 postMessage：origin=%s source 一致=%s', event.origin, sourceOk)
    }
    return false
  }
  return true
}

/** SSO 消息类型（门户 ↔ 子应用协议） */
export const SSO_REFRESH_REQUEST = 'SSO_REFRESH_REQUEST'
export const SSO_REFRESH_FAILED = 'SSO_REFRESH_FAILED'

export type SsoMessageType =
  | 'SSO_AUTH'
  | 'SSO_LOGOUT'
  | typeof SSO_REFRESH_REQUEST
  | typeof SSO_REFRESH_FAILED

/** 门户已明确否决刷新（RT 失效）：等待中的子应用立即按会话死亡处理 */
let portalRefreshRejected = false
let portalRefreshInflight: { failedToken: string; promise: Promise<boolean> } | null = null

/**
 * 子应用请门户统一刷新 token。
 *
 * 跨源子应用（:3003/:3004/:3006）各有独立 localStorage，Web Locks 只在同源生效；
 * 各自拿同一枚 refresh_token 并发调 /auth/refresh 时，后端轮换是单次消费——只有一个
 * 能成功，其余 401 掉登录。门户是 token 的唯一持有/广播方，由它串行刷新再广播，
 * 从根上消除竞态。
 *
 * 返回 true 表示本地已拿到与 failedToken 不同的新 AT。
 */
export function requestPortalRefresh(
  failedToken: string,
  timeoutMs: number = SSO_WAIT_FROM_PORTAL_MS,
): Promise<boolean> {
  const current = localStorage.getItem('access_token')
  if (current && current !== failedToken) return Promise.resolve(true)
  const portal = window.opener
  if (!portal) return Promise.resolve(false)
  if (portalRefreshInflight && portalRefreshInflight.failedToken === failedToken) {
    return portalRefreshInflight.promise
  }

  portalRefreshRejected = false
  const promise = new Promise<boolean>((resolve) => {
    const startedAt = Date.now()
    const timer = setInterval(() => {
      const token = localStorage.getItem('access_token')
      if (portalRefreshRejected) {
        clearInterval(timer)
        resolve(false)
      } else if (token && token !== failedToken) {
        clearInterval(timer)
        resolve(true)
      } else if (Date.now() - startedAt >= timeoutMs) {
        clearInterval(timer)
        resolve(false)
      }
    }, 100)
    try {
      portal.postMessage({ type: SSO_REFRESH_REQUEST, failedToken }, '*')
    } catch {
      clearInterval(timer)
      resolve(false)
    }
  })
  portalRefreshInflight = { failedToken, promise }
  promise.finally(() => {
    if (portalRefreshInflight?.promise === promise) portalRefreshInflight = null
  })
  return promise
}

export function initSSOLogin(): void {
  // 监听门户 postMessage 注入 token
  window.addEventListener('message', (event: MessageEvent) => {
    // SHR-010：先校验 origin 与 source，任意窗口不得注入凭据
    if (!isTrustedSsoMessage(event)) return
    if (event.data && event.data.type === 'SSO_AUTH') {
      const { token, refresh_token, username, real_name } = event.data
      if (token) {
        // 已否决的 token 直接忽略（阻断无效 token 循环注入；门户刷新出新值后自动恢复接收）
        if (isTokenRejected(token)) return
        localStorage.setItem('access_token', token)
        if (refresh_token) {
          localStorage.setItem('refresh_token', refresh_token)
        }
        if (username) localStorage.setItem('sso_username', username)
        if (real_name) localStorage.setItem('sso_real_name', real_name)
        // 直写 localStorage 后通知版本号：store 的 token 视图才会重算
        bumpTokenEpoch()
        // 路由守卫的 waitForSsoToken 轮询检测到 token 后自动放行，无需在此跳转
      }
    } else if (event.data && event.data.type === 'SSO_LOGOUT') {
      // SHR-011：门户广播登出——子窗口立即清理本地凭据并标记已否决，
      // 后续任何重放注入都会被拒；同时通知路由守卫/重定向逻辑（清空即触发）
      const token = localStorage.getItem('access_token')
      if (token) markTokenRejected(token)
      clearSSOToken()
    } else if (event.data && event.data.type === SSO_REFRESH_FAILED) {
      // 门户刷新被后端否决：本会话已死，结束 requestPortalRefresh 的等待
      portalRefreshRejected = true
      const token = localStorage.getItem('access_token')
      if (token) markTokenRejected(token)
      clearSSOToken()
    }
  })
}

/**
 * SHR-011：向所有子窗口广播登出/令牌吊销（Portal 侧在登出时调用；
 * 子应用 clearSSOToken 后守卫等待期超时自会走门户登录页）。
 * 注意：发送后应停止向子窗口重发已登出的 token（Portal.vue 批次接入）。
 */
export function broadcastLogoutToChildren(children: Array<Window | null | undefined>): void {
  for (const win of children) {
    if (!win) continue
    try {
      // 登出广播不含任何凭据，'*' 只为兼容跨源子窗口（读取其 location.origin 会抛 SecurityError）
      win.postMessage({ type: 'SSO_LOGOUT' }, '*')
    } catch {
      // 受子应用未就绪等情况：忽略单窗口失败
    }
  }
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
  bumpTokenEpoch()
}
