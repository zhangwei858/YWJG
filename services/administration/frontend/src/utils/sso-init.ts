/**
 * SSO 单点登录初始化
 * 通过 postMessage 从门户窗口接收 token（安全，不经过 URL）
 */

/** 路由守卫等待门户注入 token 的窗口期（毫秒） */
const SSO_WAIT_MS = 2000

export function initSSOLogin(): void {
  // 监听器常驻（不设超时、不注销）：门户可能随时补发登录态
  //（例如复用已打开的窗口），重复消息幂等处理，无副作用
  window.addEventListener('message', (event: MessageEvent) => {
    if (event.data && event.data.type === 'SSO_AUTH') {
      const { token, refresh_token, username, real_name } = event.data
      if (token) {
        localStorage.setItem('access_token', token)
        if (refresh_token) {
          localStorage.setItem('refresh_token', refresh_token)
        } else if (!localStorage.getItem('refresh_token')) {
          localStorage.setItem('refresh_token', `ssotoken_${Date.now()}`)
        }
        if (username) localStorage.setItem('sso_username', username)
        if (real_name) localStorage.setItem('sso_real_name', real_name)

        // 若当前停在登录页，收到 token 后自动进入目标页
        if (window.location.pathname === '/login') {
          const redirect = new URLSearchParams(window.location.search).get('redirect') || '/'
          window.location.replace(redirect)
        }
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
