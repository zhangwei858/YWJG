/**
 * Token 存储的响应式版本号。
 *
 * localStorage 是凭据的唯一权威来源（SHR-012），但它本身不是响应式数据源：
 * 直接把它包成 computed 时依赖图为空，首次读取到的值会被永久缓存。
 * 读侧必须依赖本版本号——凡是写 localStorage 凭据的地方都 bump 一次，
 * 否则 auth.isLoggedIn 在登录后依然是假值，路由守卫会把首页弹回登录页。
 */
import { ref } from 'vue'

export const tokenEpoch = ref(0)

export function bumpTokenEpoch(): void {
  tokenEpoch.value++
}

/** 在 computed getter 里调用一次，把版本号登记为该 getter 的依赖 */
export function touchTokenEpoch(): void {
  void tokenEpoch.value
}
