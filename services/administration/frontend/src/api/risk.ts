/**
 * 风险预警 API
 */
import request from '@/utils/request'

/** 规则创建参数 */
export interface RiskRuleCreateData {
  rule_code: string
  rule_name: string
  rule_category?: string
  trigger_condition: Record<string, any>
  alert_level?: number
  notify_roles?: string[]
  is_active?: number
}

/** 规则更新参数 */
export interface RiskRuleUpdateData {
  rule_name?: string
  trigger_condition?: Record<string, any>
  alert_level?: number
  notify_roles?: string[]
  is_active?: number
}

/** 预警记录项 */
export interface RiskAlert {
  id: number
  rule_id: number
  rule_code: string
  rule_name: string
  triggered_by: number | null
  triggered_by_name: string
  entity_type: string
  entity_id: number
  alert_level: number
  alert_level_name: string
  alert_message: string
  status: number
  status_name: string
  handled_by: number | null
  handled_by_name: string
  handled_at: string | null
  handle_note: string
  created_at: string
}

/** 预警记录列表查询参数 */
export interface RiskAlertQuery {
  page?: number
  page_size?: number
  rule_id?: number
  status?: number
  alert_level?: number
}

/** 规则分页响应 */
export interface RiskRuleList {
  items: RiskRule[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

/** 预警分页响应 */
export interface RiskAlertList {
  items: RiskAlert[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface RiskRule {
  id: number
  rule_code: string
  rule_name: string
  rule_category: string
  trigger_condition: Record<string, any>
  alert_level: number
  alert_level_name: string
  notify_roles: string[]
  is_active: number
  is_active_name: string
  created_at: string | null
  updated_at: string | null
}

/** 获取规则列表 */
export function getRiskRules(params: { page?: number; page_size?: number; rule_category?: string; is_active?: number }) {
  return request.get<any, RiskRuleList>('/risks/rules', { params })
}

/** 创建规则 */
export function createRiskRule(data: RiskRuleCreateData) {
  return request.post('/risks/rules', data)
}

/** 更新规则 */
export function updateRiskRule(id: number, data: RiskRuleUpdateData) {
  return request.put(`/risks/rules/${id}`, data)
}

/** 删除规则 */
export function deleteRiskRule(id: number) {
  return request.delete(`/risks/rules/${id}`)
}

/** 获取预警列表 */
export function getRiskAlerts(params: RiskAlertQuery) {
  return request.get<any, RiskAlertList>('/risks/alerts', { params })
}

/** 处理预警 */
export function handleRiskAlert(id: number, data: { handle_note: string }) {
  return request.post(`/risks/alerts/${id}/handle`, data)
}
