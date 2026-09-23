/**
 * 机构管理 API（共享实现，仅指定本服务的 API 前缀）
 */
import { createInstitutionApi } from '@ywjg/shared/institution'

export type { Institution } from '@ywjg/shared/institution'

const api = createInstitutionApi('/api/v1/cooperation')

export const getInstitutions = api.getInstitutions
export const getCurrentOrg = api.getCurrentOrg
