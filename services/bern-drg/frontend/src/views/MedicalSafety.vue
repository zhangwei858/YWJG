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
        <span class="filter-label">安全指标</span>
        <el-select
          v-model="selected"
          filterable
          placeholder="选择指标"
          style="width: 360px"
        >
          <el-option
            v-for="ind in report?.indicators ?? []"
            :key="ind.code"
            :value="ind.code"
            :label="`${ind.code} ${ind.name}${ind.detectable ? '' : '（首页数据不可判定）'}`"
            :disabled="!ind.detectable"
          />
        </el-select>
        <el-button type="primary" :icon="Search" @click="loadReport">查询</el-button>
        <el-button :icon="Download" @click="handleExport">导出数据</el-button>
      </div>
    </el-card>

    <!-- 汇总 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">医疗安全指标 · {{ currentName }}（按科室）</div>
      </template>
      <el-table :data="rows" stripe border size="small" v-loading="loading">
        <el-table-column type="index" label="序号" width="55" />
        <el-table-column prop="dept" label="科室" min-width="160" />
        <el-table-column prop="total" label="出院例数" width="100" align="right" sortable />
        <el-table-column prop="surgeries" label="手术例数" width="100" align="right" sortable />
        <el-table-column label="发生例数" width="100" align="right">
          <template #default="{ row }">{{ row[`${selected}_count`] ?? 0 }}</template>
        </el-table-column>
        <el-table-column label="发生率(%)" width="110" align="right">
          <template #default="{ row }">
            <span :class="{ 'text-danger': (row[`${selected}_rate`] ?? 0) > 0 }">
              {{ fmtNum(row[`${selected}_rate`]) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="分母口径" min-width="200">
          <template #default>
            <span class="text-muted">{{ denominatorNote }}</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import { getMedicalSafety, exportExcelReport, type MedicalSafetyRow } from '@/api/excelReports'

/** 手术相关指标：分母=手术例数（与后端 SAFETY_INDICATORS 口径一致） */
const SURGERY_DENOM = new Set([
  'S01','S02','S03','S04','S05','S06','S07','S08','S09','S10','S11',
  'S12','S13','S14','S15','S16','S17','S18','S19','S20','S21','S22','S29',
])

const loading = ref(false)
const monthKey = ref('')
const selected = ref('S01')
const report = ref<Awaited<ReturnType<typeof getMedicalSafety>> | null>(null)

const rows = computed<MedicalSafetyRow[]>(() => report.value?.items ?? [])
const currentName = computed(() => {
  const ind = report.value?.indicators.find(i => i.code === selected.value)
  return ind ? `${ind.code} ${ind.name}` : '-'
})
const denominatorNote = computed(() =>
  SURGERY_DENOM.has(selected.value) ? '手术病例数（手术相关指标）' : '出院病例数'
)

function fmtNum(v: number | null | undefined): string {
  if (v == null) return '-'
  return Number(v).toFixed(2)
}

async function loadReport() {
  loading.value = true
  try {
    report.value = await getMedicalSafety({ month_key: monthKey.value || undefined })
  } catch { /* 拦截器已提示 */ }
  finally { loading.value = false }
}

async function handleExport() {
  try {
    const res = await exportExcelReport({ report_type: 'medical_safety', month_key: monthKey.value || undefined })
    const blob = new Blob([JSON.stringify(res.items, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `医疗安全指标_${monthKey.value || '全部'}.json`
    a.click()
    URL.revokeObjectURL(url)
  } catch { /* 拦截器已提示 */ }
}

onMounted(() => { loadReport() })
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.filter-card .filter-bar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.filter-label { font-size: 13px; color: #64748b; white-space: nowrap; }
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }
.text-muted { color: #909399; font-size: 12px; }
.text-danger { color: #f56c6c; font-weight: 600; }
</style>
