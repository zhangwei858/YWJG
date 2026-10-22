/**
 * Axios 请求封装工厂：统一加 Token、统一错误处理。
 *
 * 各服务前端通过 createRequest('/api/v1/xxx') 创建自己的实例，
 * 拦截器行为全项目一致：
 *   - 200 响应：返回 response.data.data（业务数据）
 *   - 401 三层递进处理（详见服务架构全景图"认证与会话管理"）：
 *       第一层：用 refresh_token 静默刷新（单飞锁防并发重复刷新），成功后重放原请求
 *       第二层：刷新失败（7 天到期/被轮换吊销）→ 标记死 token 防门户循环灌入 → 跳门户登录页
 *       第三层：门户子窗口短暂等待门户重发新 token（轮换后救援），等不到才跳转
 *   - 其他非 200：触发 ElMessage 并 reject
 *   - 网络错误：触发 ElMessage 并 reject
 */
import axios, { AxiosError, type AxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import {
  isChildApp,
  markTokenRejected,
  redirectToPortalLogin,
  waitForSsoRefresh,
} from '../sso'
import { bumpTokenEpoch } from '../auth/token-epoch'

// 401 提示节流：并发请求同时失效时只弹一次
let last401MsgAt = 0

interface ErrorBody {
  message?: string
  detail?: unknown
}

/**
 * UACA-021：后端契约统一为 {code,message,data}，但除 uaca 外的服务仍会返回
 * FastAPI 原生 {detail}，且校验失败时 detail 是对象数组——直接塞给 ElMessage
 * 会渲染成 [object Object]。此处按类型收敛成可读文案。
 */
function extractErrorMsg(data?: ErrorBody): string {
  if (data?.message) return data.message
  const detail = data?.detail
  if (typeof detail === 'string' && detail) return detail
  if (Array.isArray(detail)) {
    const parts = detail
      .map((item: any) => {
        const loc = Array.isArray(item?.loc)
          ? item.loc.filter((x: string) => x !== 'body').join('.')
          : ''
        return loc ? `${loc}: ${item?.msg}` : String(item?.msg ?? '')
      })
      .filter(Boolean)
    if (parts.length) return `参数校验失败：${parts.join('；')}`
  }
  return '请求失败'
}

// =====================================================
// 第一层：静默刷新（单飞锁——并发 401 共享同一次 /auth/refresh）
// =====================================================
// 按 apiBase 隔离：每个服务后端各一把锁
const refreshInflight = new Map<string, Promise<string | null>>()

function refreshAccessToken(apiBase: string): Promise<string | null> {
  const existing = refreshInflight.get(apiBase)
  if (existing) return existing

  const p = (async () => {
    const rt = localStorage.getItem('refresh_token')
    if (!rt) return null
    try {
      // 裸 axios 直调（绕开本拦截器），避免刷新请求自身 401 造成递归
      const res = await axios.post(
        `${apiBase}/auth/refresh`,
        { refresh_token: rt },
        { timeout: 10000 },
      )
      const body = res.data
      if (body && body.code === 200 && body.data && body.data.access_token) {
        localStorage.setItem('access_token', body.data.access_token)
        // 后端轮换：旧 refresh_token 立即作废，必须保存新值
        if (body.data.refresh_token) {
          localStorage.setItem('refresh_token', body.data.refresh_token)
        }
        // 绕过 store setter 的直写必须通知版本号，否则 store 里的 token 视图不更新
        bumpTokenEpoch()
        return body.data.access_token as string
      }
      return null
    } catch {
      return null
    }
  })().finally(() => refreshInflight.delete(apiBase))

  refreshInflight.set(apiBase, p)
  return p
}

export function createRequest(apiBase: string) {
  const instance = axios.create({
    baseURL: apiBase,
    timeout: 30000,
  })

  // 请求拦截器：自动加 Token
  instance.interceptors.request.use(
    (config) => {
      const token = localStorage.getItem('access_token')
      if (token) {
        config.headers.Authorization = `Bearer ${token}`
      }
      return config
    },
    (error) => Promise.reject(error),
  )

  // 响应拦截器：统一错误处理，返回解包后的业务数据
  instance.interceptors.response.use(
    (response) => {
      const data = response.data
      if (data && typeof data === 'object' && 'code' in data) {
        if (data.code === 200) {
          return data.data
        }
        ElMessage.error(data.message || '请求失败')
        return Promise.reject(new Error(data.message || '请求失败'))
      }
      return data
    },
    async (error: AxiosError<ErrorBody>) => {
      if (error.response) {
        const { status, data } = error.response
        const msg = extractErrorMsg(data)
        const cfg = error.config as (AxiosRequestConfig & { _retried?: boolean }) | undefined

        if (status === 401) {
          // 认证接口自身 401（密码错误/refresh 无效）不参与刷新重放，走原清理逻辑
          const url: string = cfg?.url || ''
          const isAuthApi = url.includes('/auth/login') || url.includes('/auth/refresh')

          /** 用指定 token 重放原请求（仅一次） */
          const replay = (token: string) => {
            if (!cfg) return Promise.reject(error)
            cfg._retried = true
            cfg.headers = cfg.headers || {}
            ;(cfg.headers as Record<string, string>).Authorization = `Bearer ${token}`
            return instance.request(cfg)
          }

          if (!isAuthApi && cfg && !cfg._retried) {
            // ---- 第一层：静默刷新 + 重放 ----
            const failedToken = String(
              (cfg.headers as Record<string, string>)?.Authorization || '',
            ).replace(/^Bearer\s+/, '')
            const currentToken = localStorage.getItem('access_token')

            if (failedToken && currentToken && failedToken !== currentToken) {
              // 其他并发请求已完成刷新：直接用新 token 重放，无需再刷
              return replay(currentToken)
            }

            const newToken = await refreshAccessToken(apiBase)
            if (newToken) return replay(newToken)

            // ---- 第二层：刷新失败，会话真死（refresh 7 天到期/被轮换吊销）----
            if (failedToken) markTokenRejected(failedToken) // 阻断门户循环灌入死 token（防闪屏）
            localStorage.removeItem('access_token')
            localStorage.removeItem('refresh_token')
            bumpTokenEpoch()

            if (window.opener) {
              // ---- 第三层：门户子窗口救援 ----
              // 门户可能已自行轮换出新 token 并持续重发（500ms），
              // 短暂等待新值到达（SSO 监听器会忽略上面已否决的旧值）
              const rescued = await waitForSsoRefresh()
              const fresh = localStorage.getItem('access_token')
              if (rescued && fresh && fresh !== failedToken) return replay(fresh)
              redirectToPortalLogin()
            } else if (isChildApp()) {
              // 直开子服务窗口：无人会重发 token，直接跳门户登录页（登录后跳回）
              if (Date.now() - last401MsgAt > 2000) {
                ElMessage.error('登录已过期，请重新登录')
                last401MsgAt = Date.now()
              }
              redirectToPortalLogin()
            } else if (!window.location.pathname.startsWith('/login')) {
              // 门户自身：跳本应用登录页
              if (Date.now() - last401MsgAt > 2000) {
                ElMessage.error('登录已过期，请重新登录')
                last401MsgAt = Date.now()
              }
              window.location.href = '/login'
            }
          } else {
            // 认证接口 401 / 已重放仍 401：清理后跳转
            // 提示后端 message（如"用户名或密码错误"）——登录页依赖此处报错
            if (Date.now() - last401MsgAt > 2000) {
              ElMessage.error(msg || '登录已失效')
              last401MsgAt = Date.now()
            }
            localStorage.removeItem('access_token')
            localStorage.removeItem('refresh_token')
            bumpTokenEpoch()
            if (window.opener) {
              // 门户打开的子窗口：不整页跳转——路由守卫正在等待门户重发 SSO，
              // 只清 token，由守卫决定恢复（重注入）或跳门户登录页
            } else if (isChildApp()) {
              redirectToPortalLogin()
            } else if (!window.location.pathname.startsWith('/login')) {
              if (Date.now() - last401MsgAt > 2000) {
                ElMessage.error('登录已过期，请重新登录')
                last401MsgAt = Date.now()
              }
              window.location.href = '/login'
            }
          }
        } else if (status === 403) {
          // UACA-012：403 有两类——权限不足 / 密码已过期，后端 message 才区分得开
          ElMessage.error(data?.message || '权限不足')
        } else if (status >= 500) {
          ElMessage.error('服务器异常，请稍后重试')
        } else {
          ElMessage.error(msg)
        }
      } else if (error.request) {
        ElMessage.error('网络异常，请检查后端服务')
      } else {
        ElMessage.error(error.message || '未知错误')
      }
      return Promise.reject(error)
    },
  )

  // 导出类型化的 request，返回值类型为 Promise<any>（与拦截器解包行为一致）
  const typedRequest = {
    get: <T = any>(url: string, config?: AxiosRequestConfig): Promise<T> =>
      instance.get(url, config).then((r: any) => r) as any,
    post: <T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> =>
      instance.post(url, data, config).then((r: any) => r) as any,
    put: <T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> =>
      instance.put(url, data, config).then((r: any) => r) as any,
    delete: <T = any>(url: string, config?: AxiosRequestConfig): Promise<T> =>
      instance.delete(url, config).then((r: any) => r) as any,
    patch: <T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> =>
      instance.patch(url, data, config).then((r: any) => r) as any,
  }

  return { instance, request: typedRequest }
}

export type { AxiosRequestConfig }
