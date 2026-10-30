<template>
  <div class="drg-group-detail" v-loading="loading">
    <el-page-header @back="goBack" class="page-header">
      <template #content>
        <span>病组分析明细</span>
        <span v-if="detail" class="text-secondary ml-1">{{ detail.drg_code }}</span>
      </template>
    </el-page-header>

    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-header"><span>基本信息</span></div></template>
      <el-descriptions :column="3" size="small" border v-if="detail">
        <el-descriptions-item label="DRG编码">{{ detail.drg_code }}</el-descriptions-item>
        <el-descriptions-item label="DRG名称">{{ detail.drg_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="MDC">{{ detail.mdc_code || '-' }}</el-descriptions-item>
        <el-descriptions-item label="分析周期">{{ detail.analysis_period || '-' }}</el-descriptions-item>
        <el-descriptions-item label="风险等级">
          <el-tag :type="riskTag(detail.risk_level)" size="small">{{ detail.risk_level_name || '-' }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="更新时间">{{ detail.updated_at || '-' }}</el-descriptions-item>
      </el-descriptions>
      <el-empty v-else-if="!loading" description="未找到该病组的分析数据" :image-size="60" />
    </el-card>

    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-header"><span>核心指标</span></div></template>
      <el-descriptions :column="3" size="small" border v-if="detail">
        <el-descriptions-item label="病例数">{{ detail.case_count }}</el-descriptions-item>
        <el-descriptions-item label="例均住院日">{{ detail.avg_los != null ? detail.avg_los.toFixed(2) + ' 天' : '-' }}</el-descriptions-item>
        <el-descriptions-item label="例均费用">{{ detail.avg_cost != null ? detail.avg_cost.toLocaleString() + ' 元' : '-' }}</el-descriptions-item>
        <el-descriptions-item label="费用区间">
          {{ detail.cost_range_low != null ? detail.cost_range_low.toLocaleString() : '-' }}
          ~
          {{ detail.cost_range_high != null ? detail.cost_range_high.toLocaleString() : '-' }}
        </el-descriptions-item>
        <el-descriptions-item label="死亡例数">{{ detail.mortality_count }}</el-descriptions-item>
        <el-descriptions-item label="再入院例数">{{ detail.readmission_count }}</el-descriptions-item>
        <el-descriptions-item label="并发症例数">{{ detail.complication_count }}</el-descriptions-item>
        <el-descriptions-item label="总权重">{{ detail.weight_total ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="总点数">{{ detail.points_total ?? '-' }}</el-descriptions-item>
      </el-descriptions>
    </el-card>

    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-header"><span>历史周期趋势</span></div></template>
      <el-table :data="detail?.history ?? []" stripe border size="small">
        <el-table-column prop="period" label="周期" width="110" />
        <el-table-column prop="case_count" label="病例数" width="90" align="right" />
        <el-table-column label="例均住院日" width="120" align="right">
          <template #default="{ row }">{{ row.avg_los != null ? row.avg_los.toFixed(2) : '-' }}</template>
        </el-table-column>
        <el-table-column label="例均费用" width="130" align="right">
          <template #default="{ row }">{{ row.avg_cost != null ? row.avg_cost.toLocaleString() : '-' }}</template>
        </el-table-column>
        <el-table-column prop="mortality_count" label="死亡例数" width="100" align="right" />
        <el-table-column label="总权重" align="right">
          <template #default="{ row }">{{ row.weight_total ?? '-' }}</template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { getGroupAnalysisDetail, type GroupAnalysisDetail } from '@/api/groupAnalysis'

const router = useRouter()
const route = useRoute()

const loading = ref(false)
const detail = ref<GroupAnalysisDetail | null>(null)

const drgCode = computed(() => String(route.params.drgCode ?? ''))

function goBack() {
  router.back()
}

function riskTag(level: number): string {
  return level === 1 ? 'success' : level === 2 ? 'warning' : 'danger'
}

async function loadDetail() {
  if (!drgCode.value) return
  loading.value = true
  try {
    const res: any = await getGroupAnalysisDetail(drgCode.value)
    detail.value = res
  } catch { /* 拦截器已提示 */ }
  finally { loading.value = false }
}

onMounted(loadDetail)
</script>

<style scoped>
.page-header { margin-bottom: 0 }
.card-header { display: flex; justify-content: space-between; align-items: center }
.text-secondary { color: var(--text-secondary); font-size: 12px }
.ml-1 { margin-left: 6px }
</style>
