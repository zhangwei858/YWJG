/**
 * 已否决 token 的有界登记表（SHR-035：原实现是无界 `Set<string>`）。
 *
 * 每条记录都是一串 ~600 字符的 JWT，且只有"加"没有"删"路径：门户长时间开着
 * 反复登出/过期，登记表就单调增长，永不回收。这里按 access token 自身的 exp
 * 到期即失效（后端侧该 token 也已自然过期，留著没有意义），再加容量上限兜底。
 * 不依赖浏览器 API，可在 Node 直接 import 单测。
 */

/** 无法从 token 解析出 exp 时的兜底存活期：与 access token 最长有效期同量级 */
export const REJECT_FALLBACK_TTL_MS = 30 * 60 * 1000

/** 容量上限：超限时按到期时间淘汰最旧的，正常会话规模远达不到 */
export const REJECT_MAX_ENTRIES = 200

/** 从 JWT 里读 exp（秒）。只做 base64url 解码，不校验签名——用途是算存活期。 */
export function tokenExpireAtMs(jwt?: string): number | null {
  if (!jwt) return null
  const seg = jwt.split('.')[1]
  if (!seg) return null
  try {
    const json = atob(seg.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(seg.length / 4) * 4, '='))
    const exp = JSON.parse(json)?.exp
    return typeof exp === 'number' && Number.isFinite(exp) ? exp * 1000 : null
  } catch {
    return null
  }
}

export class TokenRejectList {
  /** token -> 到期时间戳（毫秒） */
  private readonly deadlines = new Map<string, number>()
  private readonly maxEntries: number
  private readonly fallbackTtlMs: number

  // 不用构造函数参数属性（TS parameter property）：Node 的 strip-only 模式不支持，
  // 而这个文件要在 Node 直接跑单测
  constructor(maxEntries: number = REJECT_MAX_ENTRIES, fallbackTtlMs: number = REJECT_FALLBACK_TTL_MS) {
    this.maxEntries = maxEntries
    this.fallbackTtlMs = fallbackTtlMs
  }

  add(token: string, now: number = Date.now()): void {
    if (!token) return
    const exp = tokenExpireAtMs(token)
    // 本身已经过期的 token 不登记：后端按过期拒绝，注入它成不了，留着只是占位
    if (exp !== null && exp <= now) return
    this.deadlines.set(token, exp ?? now + this.fallbackTtlMs)
    this.prune(now)
    // 兜底：大量同到期时间的 token（例如一次性灌入）仍超容量时，按插入序淘汰最旧
    while (this.deadlines.size > this.maxEntries) {
      const oldest = this.deadlines.keys().next()
      if (oldest.done) break
      this.deadlines.delete(oldest.value)
    }
  }

  has(token: string, now: number = Date.now()): boolean {
    if (!token) return false
    const until = this.deadlines.get(token)
    if (until === undefined) return false
    if (until <= now) {
      this.deadlines.delete(token)
      return false
    }
    return true
  }

  /** 清掉已到期条目（调用方在事件循环里顺带触发，不需要定时器） */
  prune(now: number = Date.now()): number {
    let removed = 0
    for (const [token, until] of this.deadlines) {
      if (until <= now) {
        this.deadlines.delete(token)
        removed++
      }
    }
    return removed
  }

  get size(): number {
    return this.deadlines.size
  }

  clear(): void {
    this.deadlines.clear()
  }
}
