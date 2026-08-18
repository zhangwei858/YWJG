<template>
  <div class="report-page">
    <!-- 筛选栏 -->
    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <span class="filter-label">出院月份</span>
        <el-date-picker
          v-model="monthKey"
          type="month"
          placeholder="全部期间"
          value-format="YYYY-MM"
          clearable
          style="width: 150px"
        />
        <el-button type="primary" :icon="Search" @click="loadReport">查询</el-button>
        <el-button :icon="Download" @click="handleExport">导出数据</el-button>
      </div>
    </el-card>

    <!-- 全院指标 -->
    <div class="stat-row mt-md">
      <el-card shadow="never" class="stat-card">
        <div class="stat-label">全院低风险组死亡率</div>
        <div class="stat-value">{{ report?.low_risk_death_ratio_hospital != null ? report.low_risk_death_ratio_hospital + '%' : '-' }}</div>
      </el-card>
    </div>

    <!-- 科室明细 -->
    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-header">医疗质量指标（按科室）</div></template>
      <el-table :data="report?.items ?? []" stripe border size="small" v-loading="loading">
        <el-table-column type="index" label="序号" width="55" fixed />
        <el-table-column prop="dept" label="科室" min-width="140" fixed />
        <el-table-column prop="total" label="出院例数" width="95" align="right" sortable />
        <el-table-column label="手术占比(%)" width="100" align="right">
          <template #default="{ row }">{{ fmt(row.surgery_ratio) }}</template>
        </el-table-column>
        <el-table-column label="微创手术占比(%)" width="120" align="right">
          <template #default="{ row }">{{ fmt(row.minimal_ratio) }}</template>
        </el-table-column>
        <el-table-column label="三级手术占比(%)" width="120" align="right">
          <template #default="{ row }">{{ fmt(row.level3_ratio) }}</template>
        </el-table-column>
        <el-table-column label="四级手术占比(%)" width="120" align="right">
          <template #default="{ row }">{{ fmt(row.level4_ratio) }}</template>
        </el-table-column>
        <el-table-column label="并发症发生率(%)" width="125" align="right">
          <template #default="{ row }">
            <span :class="{ 'text-danger': (row.complication_ratio ?? 0) > 5 }">{{ fmt(row.complication_ratio) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="Ⅰ类切口感染率(%)" width="135" align="right">
          <template #default="{ row }">{{ fmt(row.inc1_infection_ratio) }}</template>
        </el-table-column>
        <el-table-column label="低风险组死亡率(%)" width="130" align="right">
          <template #default="{ row }">{{ fmt(row.low_risk_death_ratio) }}</template>
        </el-table-column>
        <el-table-column label="平均住院日" width="95" align="right">
          <template #default="{ row }">{{ fmt(row.avg_los) }}</template>
        </el-table-column>
        <el-table-column prop="transferred_down" label="下转人次" width="95" align="right" sortable />
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import { getMedicalQuality, exportExcelReport } from '@/api/excelReports'

const loading = ref(false)
const monthKey = ref('')
const report = ref<Awaited<ReturnType<typeof getMedicalQuality>> | null>(null)

function fmt(v: number | null | undefined): string {
  if (v == null) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

async function loadReport() {
  loading.value = true
  try {
    report.value = await getMedicalQuality({ month_key: monthKey.value || undefined })
  } catch { /* 拦截器已提示 */ }
  finally { loading.value = false }
}

async function handleExport() {
  try {
    const res = await exportExcelReport({ report_type: 'medical_quality', month_key: monthKey.value || undefined })
    const blob = new Blob([JSON.stringify(res.items, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `医疗质量_${monthKey.value || '全部'}.json`
    a.click()
    URL.revokeObjectURL(url)
  } catch { /* 拦截器已提示 */ }
}

onMounted(() => { loadReport() })
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.filter-card .filter-bar { display: flex; align-items: center; gap: 12px; }
.filter-label { font-size: 13px; color: #64748b; white-space: nowrap; }
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }
.stat-row { display: flex; gap: 16px; }
.stat-card { flex: 1; }
.stat-label { font-size: 13px; color: #64748b; }
.stat-value { font-size: 24px; font-weight: 700; color: #1e293b; margin-top: 6px; }
.text-danger { color: #f56c6c; font-weight: 600; }
</style>
