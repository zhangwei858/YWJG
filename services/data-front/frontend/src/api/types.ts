/**
 * 公共 API 类型（data-front）
 *
 * 后端统一响应 {code, message, data}，拦截器解包后前端只拿到 data：
 *   - 写操作 data 通常为 null（message 不透传给前端），MessageResult 仅为
 *     兼容调用方 `res.message || '默认文案'` 的取值写法（运行时恒走默认文案）
 *   - data-front 当前列表接口均返回数组，无分页结构，故暂不定义 PageResult
 */
export interface MessageResult {
  message?: string
}
