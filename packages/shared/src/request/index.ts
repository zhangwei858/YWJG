/**
 * Axios 请求封装工厂：统一加 Token、统一错误处理。
 *
 * 各服务前端通过 createRequest('/api/v1/xxx') 创建自己的实例，
 * 拦截器行为全项目一致：
 *   - 200 响应：返回 response.data.data（业务数据）
 *   - 401 三层递进处理（详见服务架构全景图"认证与会话管理"）：
 *       第一层：用 refresh_token 静默刷新（本标签单飞 + Web Locks 跨标签互斥），成功后重放原请求
 *               刷新撞上网络/5xx/限流按"暂不可用"处理：保留会话、只提示重试（SHR-027）
 *       第二层：刷新被后端明确否决（7 天到期/被轮换吊销）→ 标记死 token 防门户循环灌入 → 跳门户登录页
 *       第三层：门户子窗口短暂等待门户重发新 token（轮换后救援），等不到才跳转
 *     登录接口自身的 401（密码错误）不清既有会话的 token（SHR-036）
 *   - 其他非 200：触发 ElMessage 并 reject
 *   - 网络错误：触发 ElMessage 并 reject
 */
import axios, { AxiosError, type AxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import {
  isChildApp,
  markTokenRejected,
  redirectToPortalLogin,
  requestPortalRefresh,
  waitForSsoRefresh,
} from '../sso'
import { bumpTokenEpoch } from '../auth/token-epoch'
import {
  classifyRefreshError,
  classifyRefreshResponse,
  isLoginEndpoint,
  type RefreshOutcome,
} from './session-safety'

// 401 提示节流：并发请求同时失效时只弹一次
let last401MsgAt = 0

// 链路追踪（规范 §6.2）：每请求生成/透传 X-Request-ID（uuid4 无连字符前 16 位），
// 与后端 ywjg_common.middleware.request_id 的生成规则一致，网关/后端可据此串联日志
const REQUEST_ID_HEADER = 'X-Request-ID'

function buildRequestId(): string {
  const cryptoObj = typeof crypto !== 'undefined' ? crypto : undefined
  if (cryptoObj && typeof cryptoObj.randomUUID === 'function') {
    return cryptoObj.randomUUID().replace(/-/g, '').slice(0, 16)
  }
  // 降级：无 crypto.randomUUID（非安全上下文）时用时间+随机数拼 16 位 hex
  return `${Date.now().toString(16)}${Math.floor(Math.random() * 16 ** 12).toString(16)}`
    .replace(/-/g, '')
    .slice(0, 16)
}

function throttledError(text: string): void {
  if (Date.now() - last401MsgAt > 2000) {
    ElMessage.error(text)
    last401MsgAt = Date.now()
  }
}

interface ErrorBody {
  message?: string
  detail?: unknown
  /** 5xx 契约体里的关联号（ywjg_common.exceptions.server_error 写入 data.trace_id） */
  data?: { trace_id?: string } | null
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
// 第一层：静默刷新（本标签单飞 + 跨标签互斥）
// =====================================================
// 按 apiBase 隔离：每个服务后端各一把锁
const refreshInflight = new Map<string, Promise<RefreshOutcome>>()

/**
 * SHR-026：同源多个标签页共用一份 localStorage，而刷新会**轮换** refresh token。
 * 两个标签同时到期时，后提交的那个拿的是已作废的旧 RT → 后端 401 → 该标签按
 * "会话死亡"清 token、跳登录页（互踢）。Web Locks 让「读 RT → POST → 写回」
 * 整段在同源所有标签间串行；浏览器不支持时退化为仅本标签单飞。
 */
function withTabLock<T>(name: string, fn: () => Promise<T>): Promise<T> {
  const locks = (navigator as unknown as { locks?: { request?: (n: string, f: () => Promise<T>) => Promise<T> } }).locks
  if (!locks || typeof locks.request !== 'function') return fn()
  return locks.request(name, fn)
}

function refreshAccessToken(apiBase: string, failedToken?: string): Promise<RefreshOutcome> {
  const existing = refreshInflight.get(apiBase)
  if (existing) return existing
  const p = withTabLock(`ywjg-refresh:${apiBase}`, () => runRefresh(apiBase, failedToken))
    .finally(() => refreshInflight.delete(apiBase))
  refreshInflight.set(apiBase, p)
  return p
}

/**
 * 门户处理子应用刷新请求时复用这条单飞链路：与门户自身 401 的刷新合并成一次，
 * 避免"子应用刚轮换、门户又拿旧 RT 再刷"的二次竞态。
 */
export function refreshSession(apiBase: string, failedToken?: string): Promise<RefreshOutcome> {
  return refreshAccessToken(apiBase, failedToken)
}

async function runRefresh(apiBase: string, failedToken?: string): Promise<RefreshOutcome> {
  // 排到锁后再读一次：别的标签页可能已经刷好（AT 变了），直接复用不再打后端
  const current = localStorage.getItem('access_token')
  if (current && current !== failedToken) return { kind: 'ok', token: current }

  const rt = localStorage.getItem('refresh_token')
  if (!rt) return { kind: 'fatal' }
  try {
    // 裸 axios 直调（绕开本拦截器），避免刷新请求自身 401 造成递归
    const res = await axios.post(`${apiBase}/auth/refresh`, { refresh_token: rt }, { timeout: 10000 })
    const outcome = classifyRefreshResponse(res.status, res.data)
    if (outcome.kind === 'ok') {
      localStorage.setItem('access_token', outcome.token)
      // 后端轮换：旧 refresh_token 立即作废，必须保存新值
      if (outcome.refreshToken) {
        localStorage.setItem('refresh_token', outcome.refreshToken)
      }
      // 绕过 store setter 的直写必须通知版本号，否则 store 里的 token 视图不更新
      bumpTokenEpoch()
    }
    return outcome
  } catch (e) {
    return classifyRefreshError(e)
  }
}

export function createRequest(apiBase: string) {
  const instance = axios.create({
    baseURL: apiBase,
    timeout: 30000,
  })

  // 请求拦截器：自动加 Token + X-Request-ID
  instance.interceptors.request.use(
    (config) => {
      const token = localStorage.getItem('access_token')
      if (token) {
        config.headers.Authorization = `Bearer ${token}`
      }
      // 已有请求 ID（上游/网关注入）则透传，否则本端生成
      const existing = config.headers?.[REQUEST_ID_HEADER]
      if (!existing) {
        config.headers[REQUEST_ID_HEADER] = buildRequestId()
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
          // 认证接口自身的 401 不参与刷新重放：登录失败只报错（SHR-036），
          // refresh 失败才走会话死亡清理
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

            // 门户打开的子应用：先请门户统一刷新。跨源子应用各有独立 localStorage，
            // Web Locks 管不到；各自轮换同一 RT 只有一个能成功（后端单次消费）。
            if (isChildApp() && window.opener) {
              const rescued = await requestPortalRefresh(failedToken)
              const fresh = localStorage.getItem('access_token')
              if (rescued && fresh && fresh !== failedToken) return replay(fresh)
            }

            const outcome = await refreshAccessToken(apiBase, failedToken)
            if (outcome.kind === 'ok') return replay(outcome.token)

            if (outcome.kind === 'transient') {
              // SHR-027：刷新请求撞上后端重启/网络抖动/限流，并不是"刷新凭据被否决"。
              // 此时清 token 会把一次正常登录判死，只提示可重试并保留会话。
              throttledError(
                outcome.reason === 'busy'
                  ? '服务繁忙，请稍后重试'
                  : '服务暂时不可用，请检查后端或网络后重试',
              )
              return Promise.reject(error)
            }

            // ---- 第二层：刷新被明确否决，会话真死（refresh 7 天到期/被轮换吊销）----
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
              throttledError('登录已过期，请重新登录')
              redirectToPortalLogin()
            } else if (!window.location.pathname.startsWith('/login')) {
              // 门户自身：跳本应用登录页
              throttledError('登录已过期，请重新登录')
              window.location.href = '/login'
            }
          } else if (isLoginEndpoint(url)) {
            // SHR-036：登录请求自身的 401 只说明"这次密码不对"，与当前会话无关。
            // 原实现无条件清 access/refresh token——在另一个标签页提交错密码，
            // 会把已经登录的会话一起打掉（同源 localStorage 是共享的）。
            // 登录页依赖这里的提示文案，因此照旧报错但绝不动 token、不跳转。
            throttledError(msg || '登录失败')
          } else {
            // 已重放仍 401 / refresh 接口 401：清理后跳转
            throttledError(msg || '登录已失效')
            localStorage.removeItem('access_token')
            localStorage.removeItem('refresh_token')
            bumpTokenEpoch()
            if (window.opener) {
              // 门户打开的子窗口：不整页跳转——路由守卫正在等待门户重发 SSO，
              // 只清 token，由守卫决定恢复（重注入）或跳门户登录页
            } else if (isChildApp()) {
              redirectToPortalLogin()
            } else if (!window.location.pathname.startsWith('/login')) {
              throttledError('登录已过期，请重新登录')
              window.location.href = '/login'
            }
          }
        } else if (status === 403) {
          // UACA-012：403 有两类——权限不足 / 密码已过期，后端 message 才区分得开
          ElMessage.error(data?.message || '权限不足')
        } else if (status >= 500) {
          // DF-011：后端 5xx 契约体已经带上可行动的摘要（如"源库交互失败：ORA-12541"）
          // 与关联号，一律盖成"服务器异常"等于把用户报障和日志里的那次堆栈彻底断开。
          const trace = data?.data?.trace_id
          const readable = msg && msg !== '请求失败' ? msg : '服务器异常，请稍后重试'
          ElMessage.error(trace ? `${readable}（关联号 ${trace}，报障时请附上）` : readable)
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
