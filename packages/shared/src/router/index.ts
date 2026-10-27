/**
 * 路由守卫（共享模块）
 *
 * setupChildGuards：子服务（由门户 SSO 打开）守卫 —— 未登录时等待门户注入 token
 * setupPortalGuards：门户守卫 —— 门户是统一登录入口，未登录直接进登录页
 *
 * useAuthStore 由各服务注入（pinia store 与 app 绑定）。
 */
import type { Router } from 'vue-router'
import {
  waitForSsoToken,
  waitForSsoRefresh,
  markTokenRejected,
  markChildApp,
  redirectToPortalLogin,
  SSO_WAIT_MS,
  SSO_WAIT_FROM_PORTAL_MS,
} from '../sso'

/** 各服务 auth store 需要满足的最小接口 */
export interface AuthStoreLike {
  isLoggedIn: boolean
  user: unknown
  token: string
  refreshToken: string
  fetchCurrentUser(): Promise<void>
  hasPerm(code: string): boolean
}

type UseAuthStore = () => AuthStoreLike

function setTitle(to: { meta: { title?: string } }): void {
  document.title = to.meta.title
    ? `${to.meta.title} - 医务监管系统`
    : '医务监管系统'
}

function checkPerm(auth: AuthStoreLike, to: { meta: { perm?: unknown } }): boolean {
  const perm = to.meta.perm as string | undefined
  return !perm || auth.hasPerm(perm)
}

const CHANGE_PW_ROUTE = 'ChangePassword'

/**
 * UACA-012：后端对密码过期账号除豁免路径外全量 403，前端据此强制落到改密页。
 * 仅当该应用注册了 ChangePassword 路由时才生效（其它服务未注册即保持原行为）；
 * 公共路由只在用户信息已加载时才拦，避免冷启动 SSO 阶段为判断过期多打一次 /auth/me。
 */
function passwordChangeRedirect(
  router: Router,
  auth: AuthStoreLike,
  to: { name?: unknown },
): { name: string } | null {
  const need = (auth.user as { need_change_password?: boolean } | null)?.need_change_password
  if (!need || to.name === CHANGE_PW_ROUTE || !router.hasRoute(CHANGE_PW_ROUTE)) return null
  return { name: CHANGE_PW_ROUTE }
}

/** 子服务守卫：等待门户 SSO 注入 token，失败跳门户登录页（子服务无独立登录页） */
export function setupChildGuards(router: Router, useAuthStore: UseAuthStore): void {
  markChildApp()
  router.beforeEach(async (to, from, next) => {
    setTitle(to)
    const auth = useAuthStore()

    // 公共路由直接放行
    if (to.meta.public) {
      const pw = passwordChangeRedirect(router, auth, to)
      if (pw) {
        next(pw)
        return
      }
      next()
      return
    }

    // 未登录 → 等待门户 SSO 注入 token（门户打开的窗口冷加载慢，放宽等待）
    if (!auth.isLoggedIn) {
      const waitMs = window.opener ? SSO_WAIT_FROM_PORTAL_MS : SSO_WAIT_MS
      const ssoArrived = await waitForSsoToken(waitMs)
      if (!ssoArrived) {
        redirectToPortalLogin(currentHref(to.fullPath))
        next(false)
        return
      }
      auth.token = localStorage.getItem('access_token') || ''
      auth.refreshToken = localStorage.getItem('refresh_token') || ''
    }

    // 已登录但用户信息未加载
    if (!auth.user) {
      const attemptToken = auth.token
      await auth.fetchCurrentUser()
      if (!auth.user && window.opener) {
        // 门户打开的窗口：首次 /auth/me 可能竞态失败（token 未就绪），
        // 丢弃本地 token 等门户 500ms 重发 SSO_AUTH 后重试一次，避免闪现登录页
        const refreshed = await waitForSsoRefresh()
        if (refreshed) {
          auth.token = localStorage.getItem('access_token') || ''
          auth.refreshToken = localStorage.getItem('refresh_token') || ''
          const retryToken = auth.token
          await auth.fetchCurrentUser()
          if (!auth.user) markTokenRejected(retryToken)
        } else {
          markTokenRejected(attemptToken)
        }
      }
      if (!auth.user) {
        // 标记失败 token，防止门户循环重发同值无效 token 造成闪动
        markTokenRejected(attemptToken)
        redirectToPortalLogin(currentHref(to.fullPath))
        next(false)
        return
      }
    }

    const pw = passwordChangeRedirect(router, auth, to)
    if (pw) {
      next(pw)
      return
    }

    if (!checkPerm(auth, to)) {
      next({ path: '/' })
      return
    }
    next()
  })
}

/** 构造带部署子路径（如 /admin/）的完整 URL，供门户登录后跳回 */
function currentHref(fullPath: string): string {
  const base = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
  return window.location.origin + base + fullPath
}

/** 门户守卫：统一登录入口，不做任何静默登录 */
export function setupPortalGuards(router: Router, useAuthStore: UseAuthStore): void {
  router.beforeEach(async (to, from, next) => {
    setTitle(to)
    const auth = useAuthStore()

    if (to.meta.public) {
      if (to.name === 'Login' && auth.isLoggedIn) {
        next({ path: '/' })
        return
      }
      next()
      return
    }

    if (!auth.isLoggedIn) {
      next({ path: '/login', query: { redirect: to.fullPath } })
      return
    }

    if (!auth.user) {
      await auth.fetchCurrentUser()
      if (!auth.user) {
        next({ path: '/login', query: { redirect: to.fullPath } })
        return
      }
    }

    const pw = passwordChangeRedirect(router, auth, to)
    if (pw) {
      next(pw)
      return
    }

    if (!checkPerm(auth, to)) {
      next({ path: '/' })
      return
    }
    next()
  })
}
