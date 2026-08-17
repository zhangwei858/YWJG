/**
 * 路由守卫（共享实现）
 * 门户是统一登录入口：未登录直接进登录页，不做任何静默登录。
 */
import { setupPortalGuards } from '@ywjg/shared/router'
import { useAuthStore } from '@/stores/auth'

export function setupGuards(router: Parameters<typeof setupPortalGuards>[0]): void {
  setupPortalGuards(router, useAuthStore)
}
