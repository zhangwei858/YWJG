/**
 * Axios 请求封装：统一加 Token、统一错误处理。
 *
 * 拦截器行为：
 *   - 200 响应：返回 response.data.data（业务数据）
 *   - 非 200：触发 ElMessage 并 reject
 *   - 网络错误：触发 ElMessage 并 reject
 *
 * TypeScript 类型：返回值类型为 Promise<any>，与拦截器解包行为一致。
 */
import axios, { AxiosError, type AxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'

const instance = axios.create({
  baseURL: '/api/v1/cooperation',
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
  (error: AxiosError<{ message?: string; detail?: string }>) => {
    if (error.response) {
      const { status, data } = error.response
      const msg = data?.message || data?.detail || '请求失败'

      if (status === 401) {
        ElMessage.error('登录已失效，请重新登录')
        localStorage.removeItem('access_token')
        localStorage.removeItem('refresh_token')
        if (!window.location.pathname.startsWith('/login')) {
          window.location.href = '/login'
        }
      } else if (status === 403) {
        ElMessage.error('权限不足')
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

export default typedRequest
export { typedRequest as request }
export type { AxiosRequestConfig }
