/**
 * 系统配置 API
 */
import request from '@/utils/request'

export interface SysConfig {
  id: number
  config_key: string
  config_value: string
  category: string
  description: string
  updated_by: number | null
  updater_name: string
  updated_at: string
}

export function listConfigs(category?: string): Promise<SysConfig[]> {
  return request.get<SysConfig[]>('/system/configs', { params: category ? { category } : {} })
}

export function updateConfig(key: string, value: string): Promise<SysConfig> {
  return request.put<SysConfig>(`/system/configs/${key}`, { config_value: value })
}
