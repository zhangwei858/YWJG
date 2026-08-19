/**
 * 路由守卫（子服务：等待门户 SSO 注入 token）
 */
import type { Router } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { setupChildGuards } from '@ywjg/shared/router'

export function setupGuards(router: Router): void {
  setupChildGuards(router, useAuthStore as any)
}
