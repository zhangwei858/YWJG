/**
 * 认证状态管理（共享实现）
 */
import { createAuthStore } from '@ywjg/shared/auth'

export const useAuthStore = createAuthStore('/api/v1/cooperation')
