/**
 * 路由守卫：登录校验、权限校验、标题设置
 */
import type { Router } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { waitForSsoToken } from '@/utils/sso-init'

export function setupGuards(router: Router): void {
  router.beforeEach(async (to, from, next) => {
    // 设置标题
    document.title = to.meta.title
      ? `${to.meta.title} - 医务监管系统`
      : '医务监管系统'

    const auth = useAuthStore()

    // 公共路由直接放行
    if (to.meta.public) {
      // 已登录用户访问登录页 → 跳转首页
      if (to.name === 'Login' && auth.isLoggedIn) {
        next({ path: '/' })
        return
      }
      next()
      return
    }

    // 未登录 → 先等待门户 SSO 注入 token（从门户打开时免二次登录）
    if (!auth.isLoggedIn) {
      const ssoArrived = await waitForSsoToken()
      if (!ssoArrived) {
        next({ path: '/login', query: { redirect: to.fullPath } })
        return
      }
      auth.token = localStorage.getItem('access_token') || ''
      auth.refreshToken = localStorage.getItem('refresh_token') || ''
    }

    // 已登录但用户信息未加载
    if (!auth.user) {
      await auth.fetchCurrentUser()
      if (!auth.user) {
        next({ path: '/login' })
        return
      }
    }

    // 权限校验
    const perm = to.meta.perm as string | undefined
    if (perm && !auth.hasPerm(perm)) {
      next({ path: '/' })
      return
    }

    next()
  })
}
