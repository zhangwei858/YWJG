/**
 * SSO 单点登录初始化
 * 通过 postMessage 从门户窗口接收 token（安全，不经过 URL）
 */
export function initSSOLogin(): void {
  function handleMessage(event: MessageEvent) {
    if (event.data && event.data.type === 'SSO_AUTH') {
      const { token, username, real_name } = event.data
      if (token) {
        localStorage.setItem('access_token', token)
        if (!localStorage.getItem('refresh_token')) {
          localStorage.setItem('refresh_token', `ssotoken_${Date.now()}`)
        }
        if (username) localStorage.setItem('sso_username', username)
        if (real_name) localStorage.setItem('sso_real_name', real_name)
      }
      // 只处理一次
      window.removeEventListener('message', handleMessage)
    }
  }
  window.addEventListener('message', handleMessage)
  // 超时清理（10秒无响应则移除监听）
  setTimeout(() => window.removeEventListener('message', handleMessage), 10000)
}

export function clearSSOToken(): void {
  localStorage.removeItem('access_token')
  localStorage.removeItem('refresh_token')
  localStorage.removeItem('sso_username')
  localStorage.removeItem('sso_real_name')
}
