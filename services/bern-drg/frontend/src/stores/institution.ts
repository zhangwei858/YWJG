/**
 * 机构状态管理（共享实现）
 */
import { createInstitutionStore } from '@ywjg/shared/institution'
import * as institutionApi from '@/api/institution'

export const useInstitutionStore = createInstitutionStore(institutionApi)
