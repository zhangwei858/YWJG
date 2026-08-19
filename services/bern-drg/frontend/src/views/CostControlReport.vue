<template>
  <div class="report-page">
    <!-- 筛选栏 -->
    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <span class="filter-label">出院日期</span>
        <el-date-picker
          v-model="monthKey"
          type="month"
          placeholder="选择月份"
          value-format="YYYY-MM"
          clearable
          style="width: 150px"
        />
        <el-button type="primary" :icon="Search" @click="loadReport">查询</el-button>
        <el-button :icon="Download" @click="handleExport">导出数据</el-button>
      </div>
    </el-card>

    <!-- 汇总表头 -->
    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-header">费用控制指标（{{ report?.total_cases ?? 0 }} 例）</div></template>
      <el-table :data="report?.indicators ?? []" stripe border size="small" v-loading="loading">
        <el-table-column type="index" label="序号" width="55" />
        <el-table-column prop="type" label="指标类型" width="100" />
        <el-table-column prop="name" label="指标名称" min-width="200" />
        <el-table-column label="本期值" width="130" align="right">
          <template #default="{ row }">
            <span>{{ fmt(row.current_value) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="上期值" width="130" align="right">
          <template #default="{ row }">
            <span>{{ fmt(row.previous_value) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="同期值" width="130" align="right">
          <template #default="{ row }">
            <span class="text-muted">-</span>
          </template>
        </el-table-column>
        <el-table-column label="环比(%)" width="110" align="right">
          <template #default="{ row }">
            <span :class="momClass(row.mom_change)">{{ fmtChange(row.mom_change) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="标杆值" width="110" align="right">
          <template #default="{ row }">
            <span>{{ row.benchmark != null ? row.benchmark.toLocaleString() : '-' }}</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import { getCostControlReport, exportIndicatorReport, type IndicatorRow } from '@/api/indicatorReports'

const loading = ref(false)
const monthKey = ref('')
const report = ref<{ period: Record<string, string>; total_cases: number; indicators: IndicatorRow[] } | null>(null)

function fmt(v: number | null | undefined): string {
  if (v == null) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

function fmtChange(v: number | null | undefined): string {
  if (v == null) return '-'
  return `${v > 0 ? '+' : ''}${v.toFixed(2)}%`
}

function momClass(v: number | null | undefined): string {
  if (v == null) return ''
  return v > 0 ? 'text-up' : v < 0 ? 'text-down' : ''
}

async function loadReport() {
  loading.value = true
  try {
    report.value = await getCostControlReport({ month_key: monthKey.value || undefined })
  } catch { /* 拦截器已提示 */ }
  finally { loading.value = false }
}

async function handleExport() {
  try {
    const res = await exportIndicatorReport({ report_type: 'cost_control', month_key: monthKey.value || undefined })
    const blob = new Blob([JSON.stringify(res.items, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `费用控制指标_${monthKey.value || '全部'}.json`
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
.text-muted { color: #909399; }
.text-up { color: #ef4444; font-weight: 600; }
.text-down { color: #10b981; font-weight: 600; }
</style>
