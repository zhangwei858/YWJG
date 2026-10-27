/**
 * 会话判定纯函数（无 axios / element-plus / vue 依赖，可在 Node 直接 import 单测）。
 *
 * 存在的理由就是 SHR-027：原实现把"刷新请求失败"一律当 `return null`，
 * 调用方据此判定会话死亡并清 token 跳登录页——于是后端重启、网络抖动、
 * 限流都会把一次正常登录打断。死亡/暂不可用必须分开。
 */

export type RefreshFailureReason = 'network' | 'server' | 'busy'

export type RefreshOutcome =
  | { kind: 'ok'; token: string; refreshToken?: string }
  /** 后端明确否决了刷新凭据（401/403/结构不对）：会话真死，可以清理并跳登录 */
  | { kind: 'fatal' }
  /** 网络异常/超时/5xx/限流：不能据此判定会话死亡，保留 token 让用户重试 */
  | { kind: 'transient'; reason: RefreshFailureReason }

/** 无响应（连接被拒/DNS/超时/预检失败）与服务器侧故障、限流都属可恢复 */
export function isTransientHttpStatus(status?: number | null): boolean {
  if (!status) return true
  return status >= 500 || status === 408 || status === 425 || status === 429
}

/** 刷新接口拿到 HTTP 响应后的判定（200 但业务码不是成功同样算否决） */
export function classifyRefreshResponse(status: number, body: any): RefreshOutcome {
  const token = body?.data?.access_token
  if (status === 200 && body?.code === 200 && typeof token === 'string' && token) {
    const rt = body?.data?.refresh_token
    return { kind: 'ok', token, refreshToken: typeof rt === 'string' ? rt : undefined }
  }
  if (isTransientHttpStatus(status)) {
    return { kind: 'transient', reason: status >= 500 ? 'server' : 'busy' }
  }
  return { kind: 'fatal' }
}

/** 刷新请求抛错时的判定：axios 错误里没有 response 就是网络层问题 */
export function classifyRefreshError(error: any): RefreshOutcome {
  const status: number | undefined = error?.response?.status
  if (isTransientHttpStatus(status)) {
    return { kind: 'transient', reason: status ? 'server' : 'network' }
  }
  return { kind: 'fatal' }
}

/**
 * SHR-036：登录接口自身的 401（密码错误）与"当前会话失效"是两回事。
 * 多标签页下，在另一页提交错密码不得清掉已登录会话的 token。
 */
export function isLoginEndpoint(url?: string): boolean {
  return !!url && url.includes('/auth/login')
}
