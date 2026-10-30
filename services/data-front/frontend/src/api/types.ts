/**
 * 公共 API 类型（data-front）——并集：ours 响应封装类型 + theirs 列表契约（DF-025）
 *
 * 后端统一响应 {code, message, data}，拦截器解包后前端只拿到 data：
 *   - 写操作 data 通常为 null（message 不透传给前端），MessageResult 仅为
 *     兼容调用方 `res.message || '默认文案'` 的取值写法（运行时恒走默认文案）
 *   - 列表接口（theirs DF-025）：裸数组改 {total, items}（分页端点再带 page/page_size），
 *     ListResult/PageResult 是这道闸门——vue-tsc 会把仍按数组消费的调用点找出来。
 */
export interface MessageResult {
  message?: string
}

export interface ListResult<T> {
  total: number
  items: T[]
}

export interface PageResult<T> extends ListResult<T> {
  page: number
  page_size: number
}
