/**
 * 认证状态管理（共享实现）
 */
import { createAuthStore } from '@ywjg/shared/auth'

// data-front 没有本地登录页，token 由统一门户下发（SHR-025）
export const useAuthStore = createAuthStore('/api/v1/df', { enableLocalLogin: false })
