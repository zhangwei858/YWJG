/**
 * 字典管理 API
 */
import request from '@/utils/request'

export interface DictItem {
  id: number
  dict_code: string
  dict_value: string
  dict_label: string
  parent_code: string | null
  sort_order: number
  is_active: number
  remark: string
  created_at: string
  updated_at: string
}

export interface DictGroup {
  dict_code: string
  item_count: number
}

export function listDictGroups(): Promise<DictGroup[]> {
  return request.get('/dicts') as any
}

export function listDictItems(dictCode: string): Promise<DictItem[]> {
  return request.get(`/dicts/${dictCode}`) as any
}

export function createDictItem(data: Partial<DictItem>): Promise<any> {
  return request.post('/dicts', data) as any
}

export function updateDictItem(id: number, data: Partial<DictItem>): Promise<any> {
  return request.put(`/dicts/${id}`, data) as any
}

export function deleteDictItem(id: number): Promise<void> {
  return request.delete(`/dicts/${id}`) as any
}
