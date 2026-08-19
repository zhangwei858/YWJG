<template>
  <div class="medical-service-analysis">
    <el-tabs v-model="activeTab" @tab-change="onTabChange">
      <!-- Tab 1：医疗服务分析（自 bern-drg 医疗服务与安全迁移） -->
      <el-tab-pane label="医疗服务分析" name="service">
        <el-card shadow="never" class="filter-card">
          <div class="filter-bar">
            <span class="filter-label">出院日期</span>
            <el-date-picker
              v-model="svcMonthKey"
              type="month"
              placeholder="选择月份"
              value-format="YYYY-MM"
              clearable
              style="width: 150px"
            />
            <el-button type="primary" :icon="Search" @click="loadSvcReport">查询</el-button>
            <el-button :icon="Download" @click="exportReport('medical_service', '医疗服务指标')">导出数据</el-button>
          </div>
        </el-card>

        <el-card shadow="never" class="mt-md">
          <template #header><div class="card-header">医疗服务与安全指标（{{ svcReport?.total_cases ?? 0 }} 例）</div></template>
          <el-table :data="svcReport?.indicators ?? []" stripe border size="small" v-loading="svcLoading">
            <el-table-column type="index" label="序号" width="55" />
            <el-table-column prop="type" label="指标类型" width="100" />
            <el-table-column prop="name" label="指标名称" min-width="240" />
            <el-table-column label="本期值" width="130" align="right">
              <template #default="{ row }">
                <span>{{ fmt(row.current_value, row.name.includes('%') ? 2 : 0) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="上期值" width="130" align="right">
              <template #default="{ row }"><span class="text-muted">-</span></template>
            </el-table-column>
            <el-table-column label="同期值" width="130" align="right">
              <template #default="{ row }"><span class="text-muted">-</span></template>
            </el-table-column>
            <el-table-column label="环比(%)" width="110" align="right">
              <template #default="{ row }"><span class="text-muted">-</span></template>
            </el-table-column>
            <el-table-column label="标杆值" width="110" align="right">
              <template #default="{ row }">
                <span>{{ row.benchmark != null ? row.benchmark.toLocaleString() : '-' }}</span>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>

      <!-- Tab 2：手术级别查询（自 bern-drg 迁移） -->
      <el-tab-pane label="手术级别查询" name="surgery" lazy>
        <el-card shadow="never">
          <div class="filter-bar">
            <el-input
              v-model="surgeryKeyword"
              placeholder="搜索医师姓名/手术名称"
              clearable
              style="width: 220px"
              @keyup.enter="surgeryPage = 1; loadSurgery()"
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <el-select v-model="surgeryLevel" placeholder="手术级别" clearable style="width: 130px" @change="surgeryPage = 1; loadSurgery()">
              <el-option label="一级手术" value="1" />
              <el-option label="二级手术" value="2" />
              <el-option label="三级手术" value="3" />
              <el-option label="四级手术" value="4" />
            </el-select>
            <el-select v-model="surgeryDept" placeholder="科室" clearable filterable style="width: 150px" @change="surgeryPage = 1; loadSurgery()">
              <el-option v-for="d in deptList" :key="d.dept_code" :label="d.dept_name" :value="d.dept_code" />
            </el-select>
            <el-button type="primary" @click="surgeryPage = 1; loadSurgery()">查询</el-button>
            <el-button @click="resetSurgery">重置</el-button>
          </div>

          <!-- 级别分布 -->
          <el-row :gutter="12" class="mt-2">
            <el-col :span="6" v-for="stat in levelStats" :key="stat.level">
              <el-card shadow="hover" class="stat-mini-card" :class="`level-${stat.level}`">
                <div class="stat-mini-label">{{ stat.label }}</div>
                <div class="stat-mini-value">{{ stat.value }}</div>
              </el-card>
            </el-col>
          </el-row>
        </el-card>

        <el-row :gutter="16" class="mt-md">
          <!-- 手术级别分布饼图 -->
          <el-col :span="10">
            <el-card shadow="never">
              <template #header><div class="card-header"><span>手术级别分布</span></div></template>
              <div ref="pieChartRef" style="height: 280px"></div>
            </el-card>
          </el-col>
          <!-- 各科室手术量柱状图 -->
          <el-col :span="14">
            <el-card shadow="never">
              <template #header><div class="card-header"><span>各科室手术量</span></div></template>
              <div ref="barChartRef" style="height: 280px"></div>
            </el-card>
          </el-col>
        </el-row>

        <el-card shadow="never" class="mt-md">
          <template #header><div class="card-header"><span>手术明细列表</span></div></template>
          <el-table :data="surgeryData" stripe v-loading="surgeryLoading" size="small" style="width: 100%">
            <el-table-column prop="patient_no" label="病案号" width="130" />
            <el-table-column prop="surgery_name" label="手术名称" min-width="180" show-overflow-tooltip />
            <el-table-column prop="surgery_level" label="手术级别" width="90" align="center">
              <template #default="{ row }">
                <el-tag :type="row.surgery_level === '4' ? 'danger' : row.surgery_level === '3' ? 'warning' : row.surgery_level === '2' ? 'info' : 'success'" size="small">
                  第{{ row.surgery_level }}级
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="dx_name" label="诊断名称" min-width="150" show-overflow-tooltip />
            <el-table-column prop="dept_name" label="科室" width="120" />
            <el-table-column prop="discharge_date" label="出院日期" width="110" />
            <el-table-column prop="los_days" label="住院天数" width="90" align="center" />
            <el-table-column prop="total_cost" label="总费用" width="100" align="right">
              <template #default="{ row }">
                {{ row.total_cost != null ? '¥' + row.total_cost.toFixed(0) : '-' }}
              </template>
            </el-table-column>
          </el-table>
          <el-pagination
            class="mt-3"
            v-model:current-page="surgeryPage"
            :page-size="surgeryPageSize"
            :total="surgeryTotal"
            small
            layout="total, prev, pager, next"
            @current-change="loadSurgery"
          />
        </el-card>
      </el-tab-pane>

      <!-- Tab 3：费用控制报表（自 bern-drg 迁移） -->
      <el-tab-pane label="费用控制报表" name="cost">
        <el-card shadow="never" class="filter-card">
          <div class="filter-bar">
            <span class="filter-label">出院日期</span>
            <el-date-picker
              v-model="costMonthKey"
              type="month"
              placeholder="选择月份"
              value-format="YYYY-MM"
              clearable
              style="width: 150px"
            />
            <el-button type="primary" :icon="Search" @click="loadCostReport">查询</el-button>
            <el-button :icon="Download" @click="exportReport('cost_control', '费用控制指标')">导出数据</el-button>
          </div>
        </el-card>

        <el-card shadow="never" class="mt-md">
          <template #header><div class="card-header">费用控制指标（{{ costReport?.total_cases ?? 0 }} 例）</div></template>
          <el-table :data="costReport?.indicators ?? []" stripe border size="small" v-loading="costLoading">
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
              <template #default="{ row }"><span class="text-muted">-</span></template>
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
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import {
  getMedicalServiceReport,
  getCostControlReport,
  exportIndicatorReport,
  getSurgeryLevelRecords,
  getAnalyticsFilters,
  type SurgeryRecord,
  type IndicatorRow,
} from '@/api/medicalAnalytics'

const activeTab = ref('service')

// =====================================================
// Tab 1：医疗服务分析
// =====================================================
const svcLoading = ref(false)
const svcMonthKey = ref('')
const svcReport = ref<{ period: Record<string, string>; total_cases: number; indicators: IndicatorRow[] } | null>(null)

async function loadSvcReport() {
  svcLoading.value = true
  try {
    svcReport.value = await getMedicalServiceReport({ month_key: svcMonthKey.value || undefined })
  } catch { /* 拦截器已提示 */ }
  finally { svcLoading.value = false }
}

// =====================================================
// Tab 2：手术级别查询
// =====================================================
const surgeryKeyword = ref('')
const surgeryLevel = ref<string | null>(null)
const surgeryDept = ref<string | null>(null)
const surgeryLoading = ref(false)
const surgeryPage = ref(1)
const surgeryPageSize = ref(10)
const surgeryTotal = ref(0)
const surgeryData = ref<SurgeryRecord[]>([])
const deptList = ref<Array<{ dept_code: string; dept_name: string; discharges: number }>>([])

const pieChartRef = ref<HTMLElement>()
const barChartRef = ref<HTMLElement>()
let pieChart: echarts.ECharts | null = null
let barChart: echarts.ECharts | null = null

const levelStats = computed(() => {
  return [1, 2, 3, 4].map((level) => ({
    level,
    label: `${level}级手术`,
    value: surgeryData.value.filter((r) => r.surgery_level === String(level)).length,
  }))
})

function resetSurgery() {
  surgeryKeyword.value = ''
  surgeryLevel.value = null
  surgeryDept.value = null
  surgeryPage.value = 1
  loadSurgery()
}

async function loadSurgery() {
  surgeryLoading.value = true
  try {
    const data = await getSurgeryLevelRecords({
      page: surgeryPage.value,
      page_size: surgeryPageSize.value,
      keyword: surgeryKeyword.value || undefined,
      surgery_level: surgeryLevel.value ? parseInt(surgeryLevel.value) : undefined,
      dept_code: surgeryDept.value || undefined,
    })
    surgeryData.value = data.items
    surgeryTotal.value = data.total
  } catch {
    surgeryData.value = []
    surgeryTotal.value = 0
  } finally {
    surgeryLoading.value = false
    renderSurgeryCharts()
  }
}

function renderSurgeryCharts() {
  if (pieChartRef.value) {
    if (!pieChart) pieChart = echarts.init(pieChartRef.value)
    const levelCounts = [1, 2, 3, 4].map((level) => ({
      value: levelStats.value.find((s) => s.level === level)?.value || 0,
      name: `${level}级手术`,
      itemStyle: { color: ['#00A870', '#1A73E8', '#FAAD14', '#FF4D4F'][level - 1] },
    }))
    pieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { orient: 'vertical', right: 10, top: 'center' },
      series: [{
        type: 'pie',
        radius: ['40%', '70%'],
        center: ['40%', '50%'],
        avoidLabelOverlap: false,
        itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
        label: { show: false },
        emphasis: { label: { show: true, fontSize: 14, fontWeight: 'bold' } },
        data: levelCounts,
      }],
    }, true)
  }
  if (barChartRef.value) {
    if (!barChart) barChart = echarts.init(barChartRef.value)
    const deptMap: Record<string, number> = {}
    surgeryData.value.forEach((r) => {
      if (r.dept_name) deptMap[r.dept_name] = (deptMap[r.dept_name] || 0) + 1
    })
    const deptNames = Object.keys(deptMap)
    barChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: 60, right: 20, top: 10, bottom: 30 },
      xAxis: { type: 'category', data: deptNames, axisLabel: { rotate: 20 } },
      yAxis: { type: 'value', name: '手术量' },
      series: [{
        type: 'bar',
        data: deptNames.map((name) => ({ value: deptMap[name], itemStyle: { color: '#1A73E8' } })),
        barWidth: '50%',
      }],
    }, true)
  }
}

// =====================================================
// Tab 3：费用控制报表
// =====================================================
const costLoading = ref(false)
const costMonthKey = ref('')
const costReport = ref<{ period: Record<string, string>; total_cases: number; indicators: IndicatorRow[] } | null>(null)

async function loadCostReport() {
  costLoading.value = true
  try {
    costReport.value = await getCostControlReport({ month_key: costMonthKey.value || undefined })
  } catch { /* 拦截器已提示 */ }
  finally { costLoading.value = false }
}

// =====================================================
// 公共
// =====================================================
function fmt(v: number | null | undefined, digits = 2): string {
  if (v == null) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: digits })
}

function fmtChange(v: number | null | undefined): string {
  if (v == null) return '-'
  return `${v > 0 ? '+' : ''}${v.toFixed(2)}%`
}

function momClass(v: number | null | undefined): string {
  if (v == null) return ''
  return v > 0 ? 'text-up' : v < 0 ? 'text-down' : ''
}

async function exportReport(reportType: string, label: string) {
  const monthKey = reportType === 'cost_control' ? costMonthKey.value : svcMonthKey.value
  try {
    const res = await exportIndicatorReport({ report_type: reportType, month_key: monthKey || undefined })
    const blob = new Blob([JSON.stringify(res.items, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${label}_${monthKey || '全部'}.json`
    a.click()
    URL.revokeObjectURL(url)
  } catch { /* 拦截器已提示 */ }
}

async function onTabChange(tab: string) {
  if (tab === 'surgery') {
    await nextTick()
    loadSurgery()
    pieChart?.resize()
    barChart?.resize()
  }
}

function handleResize() {
  pieChart?.resize()
  barChart?.resize()
}

onMounted(async () => {
  loadSvcReport()
  loadCostReport()
  try {
    const filters = await getAnalyticsFilters()
    deptList.value = filters.departments
  } catch { /* 拦截器已提示 */ }
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  pieChart?.dispose()
  barChart?.dispose()
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.mt-2 { margin-top: 8px; }
.mt-3 { margin-top: 12px; }
.filter-card .filter-bar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.filter-label { font-size: 13px; color: #64748b; white-space: nowrap; }
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }
.text-muted { color: #909399; }
.text-up { color: #ef4444; font-weight: 600; }
.text-down { color: #10b981; font-weight: 600; }
.stat-mini-card {
  cursor: default;
  text-align: center;
  padding: 12px;
}
.stat-mini-label {
  font-size: 12px;
  color: #64748b;
  margin-bottom: 4px;
}
.stat-mini-value {
  font-size: 22px;
  font-weight: 700;
  color: #1A73E8;
}
.level-1 .stat-mini-value { color: #00A870; }
.level-2 .stat-mini-value { color: #1A73E8; }
.level-3 .stat-mini-value { color: #FAAD14; }
.level-4 .stat-mini-value { color: #FF4D4F; }
</style>
