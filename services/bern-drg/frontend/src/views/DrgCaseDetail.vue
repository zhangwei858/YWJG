<template>
  <div class="drg-case-detail" v-loading="loading">
    <el-page-header @back="goBack" class="page-header">
      <template #content>
        <span>病例明细</span>
      </template>
    </el-page-header>

    <el-row :gutter="16" class="mt-md">
      <!-- 基本信息 -->
      <el-col :span="10">
        <el-card shadow="never">
          <template #header>
            <div class="card-header"><span>基本信息</span></div>
          </template>
          <el-descriptions :column="1" size="small" border v-if="detail">
            <el-descriptions-item label="病例ID">{{ detail.record_id }}</el-descriptions-item>
            <el-descriptions-item label="病案号">{{ detail.case_info?.patient_no || '-' }}</el-descriptions-item>
            <el-descriptions-item label="患者姓名">{{ detail.case_info?.patient_name || '-' }}</el-descriptions-item>
            <el-descriptions-item label="性别 / 年龄">{{ detail.case_info?.gender || '-' }} / {{ detail.case_info?.age || '-' }}</el-descriptions-item>
            <el-descriptions-item label="科室">{{ detail.case_info?.dept_name || detail.case_info?.dept_code || '-' }}</el-descriptions-item>
            <el-descriptions-item label="入院日期">{{ detail.case_info?.admit_date || '-' }}</el-descriptions-item>
            <el-descriptions-item label="出院日期">{{ detail.case_info?.discharge_date || '-' }}</el-descriptions-item>
            <el-descriptions-item label="住院天数">{{ detail.case_info?.los_days ?? '-' }} 天</el-descriptions-item>
            <el-descriptions-item label="总费用">{{ detail.case_info?.total_cost != null ? detail.case_info.total_cost.toLocaleString() + ' 元' : '-' }}</el-descriptions-item>
            <el-descriptions-item label="自付金额">{{ detail.case_info?.self_pay != null ? detail.case_info.self_pay.toLocaleString() + ' 元' : '-' }}</el-descriptions-item>
            <el-descriptions-item label="主治医师">{{ detail.case_info?.attending_physician || '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>

      <!-- 异常信息 -->
      <el-col :span="14">
        <el-card shadow="never">
          <template #header>
            <div class="card-header"><span>异常信息</span></div>
          </template>
          <el-descriptions :column="2" size="small" border v-if="detail">
            <el-descriptions-item label="DRG编码">{{ detail.drg_code }}</el-descriptions-item>
            <el-descriptions-item label="DRG名称">{{ detail.drg_name }}</el-descriptions-item>
            <el-descriptions-item label="异常类型">
              <el-tag :type="anomalyTypeTag(detail.anomaly_type)" size="small">{{ detail.anomaly_type_name }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="严重程度">
              <el-tag :type="severityTag(detail.severity)" size="small">{{ severityLabel(detail.severity) }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="当前状态">
              <el-tag :type="statusTag(detail.status)" size="small">{{ detail.status_name }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="创建时间">{{ detail.created_at }}</el-descriptions-item>
            <el-descriptions-item label="异常详情" :span="2">
              <span class="text-secondary">{{ detail.anomaly_detail || '无' }}</span>
            </el-descriptions-item>
            <el-descriptions-item label="处理备注" :span="2">
              <span class="text-secondary">{{ detail.review_comment || '暂无备注' }}</span>
            </el-descriptions-item>
            <el-descriptions-item label="处理人" v-if="detail.reviewer_name">{{ detail.reviewer_name }}</el-descriptions-item>
            <el-descriptions-item label="处理时间" v-if="detail.reviewed_at">{{ detail.reviewed_at }}</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>

    <!-- 诊断 / 手术信息 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="12">
        <el-card shadow="never">
          <template #header><div class="card-header"><span>诊断信息</span></div></template>
          <el-space direction="vertical" :size="8" style="width:100%">
            <div class="info-row">
              <span class="info-label">主要诊断编码</span>
              <span class="info-value mono">{{ detail?.case_info?.diagnosis_code || '-' }}</span>
            </div>
            <div class="info-row">
              <span class="info-label">主要诊断名称</span>
              <span class="info-value">{{ detail?.case_info?.diagnosis_name || '-' }}</span>
            </div>
            <div class="info-row">
              <span class="info-label">主要手术操作</span>
              <span class="info-value">{{ detail?.case_info?.surgery_name || '-' }}</span>
            </div>
          </el-space>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="never">
          <template #header><div class="card-header"><span>处理记录</span></div></template>
          <el-timeline v-if="detail?.handle_logs?.length">
            <el-timeline-item
              v-for="(log, idx) in detail.handle_logs"
              :key="log.id"
              :timestamp="log.created_at"
              :type="log.status === 2 ? 'success' : log.status === 3 ? 'info' : 'warning'"
              placement="top"
            >
              <el-space direction="vertical" :size="4">
                <div>
                  <el-tag :type="statusTag(log.status)" size="small">{{ log.status_name }}</el-tag>
                  <span class="text-secondary ml-1">{{ log.anomaly_type_name }}</span>
                </div>
                <div v-if="log.review_comment" class="comment-text">{{ log.review_comment }}</div>
              </el-space>
            </el-timeline-item>
          </el-timeline>
          <el-empty v-else description="暂无处理记录" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { getAnomaly, type AnomalyDetail, ANOMALY_TYPE_MAP } from '@/api/anomaly'

const router = useRouter()
const route = useRoute()

const loading = ref(false)
const detail = ref<AnomalyDetail | null>(null)

const anomalyId = computed(() => Number(route.params.id))

function goBack() {
  router.back()
}

function anomalyTypeTag(type: string): string {
  const map: Record<string, string> = {
    misgroup: 'danger', high_cost: 'warning', long_stay: 'info',
    low_weight: '', death: 'danger', complication: 'warning',
  }
  return map[type] || ''
}

function severityTag(sev: number): string {
  if (sev >= 3) return 'danger'
  if (sev >= 2) return 'warning'
  return 'info'
}

function severityLabel(sev: number): string {
  return ['低', '中', '高'][sev - 1] || String(sev)
}

function statusTag(s: number): string {
  const map: Record<number, string> = { 0: 'danger', 1: 'warning', 2: 'success', 3: 'info' }
  return map[s] || ''
}

async function loadDetail() {
  if (!anomalyId.value) return
  loading.value = true
  try {
    const res: any = await getAnomaly(anomalyId.value)
    detail.value = res
  } catch {
    // 静默失败
  } finally {
    loading.value = false
  }
}

onMounted(loadDetail)
</script>

<style scoped>
.page-header { margin-bottom: 0 }
.card-header { display: flex; justify-content: space-between; align-items: center }
.info-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  padding: 4px 0;
}
.info-label {
  color: var(--text-secondary);
  font-size: 12px;
  flex-shrink: 0;
  width: 100px;
}
.info-value {
  text-align: right;
  word-break: break-all;
  flex: 1;
}
.mono { font-family: 'Courier New', monospace }
.text-secondary { color: var(--text-secondary); font-size: 12px }
.comment-text { font-size: 13px; color: var(--text-primary) }
.ml-1 { margin-left: 6px }
</style>
