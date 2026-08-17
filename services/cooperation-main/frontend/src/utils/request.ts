/**
 * Axios 请求封装（本服务实例）
 * 实现来自 @ywjg/shared，仅指定本服务的 API 前缀。
 */
import { createRequest } from '@ywjg/shared/request'

const { request } = createRequest('/api/v1/cooperation')

export default request
export { request }
export type { AxiosRequestConfig } from 'axios'
