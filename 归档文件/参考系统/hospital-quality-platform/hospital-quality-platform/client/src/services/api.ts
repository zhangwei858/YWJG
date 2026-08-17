import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  timeout: 15000,
});

export default api;

// ========== 通用类型 ==========
export interface Hospital {
  id: number;
  name: string;
  level: string;
  type: string;
  bed_count: number;
}

// ========== API 函数 ==========
export const apiHospitals = () => api.get<Hospital[]>('/hospitals').then(r => r.data);

export const apiDashboardOverview = (hospitalId: number) =>
  api.get('/dashboard/overview', { params: { hospitalId } }).then(r => r.data);

export const apiIndicatorTrends = (hospitalId: number) =>
  api.get('/indicators/trends', { params: { hospitalId } }).then(r => r.data);

export const apiDeptComparison = (hospitalId: number, indicatorId: number) =>
  api.get('/indicators/department-comparison', { params: { hospitalId, indicatorId } }).then(r => r.data);

export const apiIndicators = () => api.get('/indicators').then(r => r.data);
export const apiIndicatorLatest = (hospitalId: number) =>
  api.get('/indicators/latest', { params: { hospitalId } }).then(r => r.data);

export const apiCoreSystems = (hospitalId: number) =>
  api.get('/core-systems', { params: { hospitalId } }).then(r => r.data);
export const apiCoreSystemsStats = (hospitalId: number) =>
  api.get('/core-systems/stats', { params: { hospitalId } }).then(r => r.data);

export const apiWardRounds = (hospitalId: number, page = 1, pageSize = 20) =>
  api.get('/ward-rounds', { params: { hospitalId, page, pageSize } }).then(r => r.data);
export const apiWardRoundsStats = (hospitalId: number) =>
  api.get('/ward-rounds/stats', { params: { hospitalId } }).then(r => r.data);

export const apiMedicalRecords = (hospitalId: number, page = 1, pageSize = 20) =>
  api.get('/medical-records', { params: { hospitalId, page, pageSize } }).then(r => r.data);
export const apiMedicalRecordsStats = (hospitalId: number) =>
  api.get('/medical-records/stats', { params: { hospitalId } }).then(r => r.data);

export const apiSurgeries = (hospitalId: number, page = 1, pageSize = 20) =>
  api.get('/surgeries', { params: { hospitalId, page, pageSize } }).then(r => r.data);
export const apiSurgeriesStats = (hospitalId: number) =>
  api.get('/surgeries/stats', { params: { hospitalId } }).then(r => r.data);

export const apiDrugUsage = (hospitalId: number, page = 1, pageSize = 20) =>
  api.get('/drug-usage', { params: { hospitalId, page, pageSize } }).then(r => r.data);
export const apiDrugUsageStats = (hospitalId: number) =>
  api.get('/drug-usage/stats', { params: { hospitalId } }).then(r => r.data);

export const apiAlerts = (hospitalId: number, status?: string) =>
  api.get('/alerts', { params: { hospitalId, status } }).then(r => r.data);
export const apiHandleAlert = (id: number, handler: string, status: string) =>
  api.put(`/alerts/${id}/handle`, { handler, status }).then(r => r.data);

// ========== 医务管理功能清单 ==========
export const apiMedicalAdmin = () => api.get('/medical-admin').then(r => r.data);
export const apiMedicalAdminActivities = (moduleIndex: number, hospitalId: number, version = 'flagship') =>
  api.get(`/medical-admin/module/${moduleIndex}/activities`, { params: { hospitalId, version } }).then(r => r.data);

// ========== 医院等级评审系统 ==========
export const apiAccreditationOverview = (hospitalId: number) =>
  api.get('/accreditation/overview', { params: { hospitalId } }).then(r => r.data);
export const apiAccreditationChapters = (hospitalId: number) =>
  api.get('/accreditation/chapters', { params: { hospitalId } }).then(r => r.data);
export const apiAccreditationSection = (id: number, hospitalId: number) =>
  api.get(`/accreditation/section/${id}`, { params: { hospitalId } }).then(r => r.data);

// ========== DRG医保支付 ==========
export const apiDrgStats = (hospitalId: number) =>
  api.get('/drg/stats', { params: { hospitalId } }).then(r => r.data);
export const apiDrgMonthly = (hospitalId: number) =>
  api.get('/drg/monthly', { params: { hospitalId } }).then(r => r.data);
export const apiDrgDepartment = (hospitalId: number) =>
  api.get('/drg/department', { params: { hospitalId } }).then(r => r.data);
export const apiDrgCases = (hospitalId: number, page = 1, pageSize = 20) =>
  api.get('/drg/cases', { params: { hospitalId, page, pageSize } }).then(r => r.data);

// ========== 病案首页质控 ==========
export const apiHomepageQCStats = (hospitalId: number) =>
  api.get('/homepage-qc/stats', { params: { hospitalId } }).then(r => r.data);
export const apiHomepageQCCases = (hospitalId: number, page = 1, pageSize = 20) =>
  api.get('/homepage-qc/cases', { params: { hospitalId, page, pageSize } }).then(r => r.data);

// ========== 三级公立医院绩效考核 ==========
export const apiPHAssessmentOverview = (hospitalId: number) =>
  api.get('/ph-assessment/overview', { params: { hospitalId } }).then(r => r.data);
export const apiPHAssessmentIndicators = (hospitalId: number, dimension?: string) =>
  api.get('/ph-assessment/indicators', { params: { hospitalId, dimension } }).then(r => r.data);
export const apiPHAssessmentIndicator = (id: number, hospitalId: number) =>
  api.get(`/ph-assessment/indicator/${id}`, { params: { hospitalId } }).then(r => r.data);

// ========== 病历内涵质控 ==========
export const apiRecordQCStats = (hospitalId: number) =>
  api.get('/record-qc/stats', { params: { hospitalId } }).then(r => r.data);
export const apiRecordQCCases = (hospitalId: number, page = 1, pageSize = 20) =>
  api.get('/record-qc/cases', { params: { hospitalId, page, pageSize } }).then(r => r.data);
