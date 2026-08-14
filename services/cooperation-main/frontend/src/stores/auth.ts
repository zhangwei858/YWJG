/**
 * 认证状态管理
 */
import { defineStore } from 'pinia'
import { ref, computed, watch } from 'vue'
import {
  login as loginApi,
  logout as logoutApi,
  getCurrentUser,
  type LoginParams,
  type UserInfo,
} from '@/api/auth'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string>(localStorage.getItem('access_token') || '')
  const refreshToken = ref<string>(localStorage.getItem('refresh_token') || '')
  const user = ref<UserInfo | null>(null)

  const isLoggedIn = computed(() => !!token.value)
  const permissions = computed(() => new Set(user.value?.permissions || []))
  const is_admin = computed(() => user.value?.role_code === 'admin')

  watch(is_admin, (val) => {
    console.log('[auth] is_admin:', val, 'user:', user.value?.role_code, 'perms:', user.value?.permissions?.slice(0, 5))
  })

  function hasPerm(code: string): boolean {
    if (is_admin.value) return true
    return permissions.value.has(code)
  }

  async function login(params: LoginParams): Promise<void> {
    const result = await loginApi(params)
    token.value = result.access_token
    refreshToken.value = result.refresh_token
    user.value = result.user
    localStorage.setItem('access_token', result.access_token)
    localStorage.setItem('refresh_token', result.refresh_token)
  }

  async function fetchCurrentUser(): Promise<void> {
    if (!token.value) return
    try {
      user.value = await getCurrentUser()
    } catch (e) {
      // token 失效
      reset()
    }
  }

  async function logout(): Promise<void> {
    try {
      if (refreshToken.value) {
        await logoutApi(refreshToken.value)
      }
    } finally {
      reset()
    }
  }

  function reset(): void {
    token.value = ''
    refreshToken.value = ''
    user.value = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
  }

  return {
    token,
    refreshToken,
    user,
    isLoggedIn,
    permissions,
    is_admin,
    hasPerm,
    login,
    fetchCurrentUser,
    logout,
    reset,
  }
})
