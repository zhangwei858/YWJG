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
  return request.get<DictGroup[]>('/dicts')
}

export function listDictItems(dictCode: string): Promise<DictItem[]> {
  return request.get<DictItem[]>(`/dicts/${dictCode}`)
}

/** 字典项创建/更新载荷（对应后端 DictItemCreate/DictItemUpdate，部分更新全可选） */
export interface DictItemPayload {
  dict_code?: string
  dict_value?: string
  dict_label?: string
  parent_code?: string | null
  sort_order?: number
  is_active?: number
  remark?: string
}

export function createDictItem(data: DictItemPayload): Promise<DictItem> {
  return request.post<DictItem>('/dicts', data)
}

export function updateDictItem(id: number, data: DictItemPayload): Promise<DictItem> {
  return request.put<DictItem>(`/dicts/${id}`, data)
}

export function deleteDictItem(id: number): Promise<void> {
  return request.delete<void>(`/dicts/${id}`)
}
