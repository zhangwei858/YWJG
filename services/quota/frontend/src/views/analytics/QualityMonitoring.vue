<template>
  <div class="quality-page">
    <!-- 顶部 KPI 卡片 -->
    <el-row :gutter="12" v-loading="summaryLoading">
      <el-col :span="4" v-for="k in kpiCards" :key="k.key">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-label">{{ k.label }}</div>
          <div class="kpi-value" :class="k.colorClass">
            {{ k.value }}
            <span class="kpi-unit">{{ k.unit }}</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 筛选区 -->
    <el-card shadow="never" class="filter-card mt-md">
      <div class="filter-bar">
        <span class="filter-label">异常类型</span>
        <el-select v-model="alertType" style="width: 140px" @change="page=1; loadAlerts">
          <el-option label="全部" value="all" />
          <el-option label="死亡" value="death" />
          <el-option label="非医嘱离院" value="noncompliant" />
          <el-option label="超长住院" value="long_stay" />
          <el-option label="高额费用" value="high_cost" />
          <el-option label="再住院计划" value="replan" />
        </el-select>
        <span class="filter-label">月份</span>
        <el-select v-model="monthKey" placeholder="全部" clearable style="width: 130px" @change="page=1; loadAlerts">
          <el-option v-for="m in months" :key="m" :label="m" :value="m" />
        </el-select>
        <span class="filter-label">科室</span>
        <el-select v-model="deptCode" placeholder="全部" clearable filterable style="width: 160px" @change="page=1; loadAlerts">
          <el-option v-for="d in deptList" :key="d.dept_code" :label="d.dept_name" :value="d.dept_code" />
        </el-select>
        <el-input v-model="keyword" placeholder="病案号/诊断名称" clearable style="width: 200px" @keyup.enter="page=1; loadAlerts" @clear="page=1; loadAlerts" />
        <el-button type="primary" :icon="Search" @click="page=1; loadAlerts">查询</el-button>
        <el-button :icon="Download" @click="exportCsv">导出</el-button>
      </div>
    </el-card>

    <!-- 质量趋势图 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header"><span>质量趋势（近6个月）</span></div>
      </template>
      <div class="chart-box">
        <div ref="trendRef" class="chart"></div>
        <el-empty v-if="!trendData.length && !trendLoading" description="暂无数据" :image-size="60" />
      </div>
    </el-card>

    <!-- 异常病例表格 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header"><span>异常病例明细（{{ total }} 条）</span></div>
      </template>
      <el-table v-loading="loading" :data="items" stripe border @row-click="openDetail">
        <el-table-column type="index" label="序号" width="60" />
        <el-table-column prop="patient_no" label="病案号" width="120" />
        <el-table-column prop="dept_name" label="科室" width="120" />
        <el-table-column prop="dx_name" label="主要诊断" min-width="180" />
        <el-table-column prop="los_days" label="住院天数" width="90" align="right" />
        <el-table-column prop="total_cost" label="总费用(元)" width="110" align="right">
          <template #default="{ row }">{{ row.total_cost ? row.total_cost.toLocaleString() : '-' }}</template>
        </el-table-column>
        <el-table-column prop="discharge_way" label="离院方式" width="90" />
        <el-table-column prop="alert_type_name" label="异常类型" width="100">
          <template #default="{ row }">
            <el-tag :type="alertTypeTag(row.alert_type)" size="small">{{ row.alert_type_name || '-' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="discharge_date" label="出院日期" width="110" />
        <el-table-column prop="gender" label="性别" width="60" />
        <el-table-column prop="age" label="年龄" width="60" />
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click.stop="openDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[15, 20, 50]"
          layout="total, sizes, prev, pager, next, jumper"
          background
          @size-change="loadAlerts"
          @current-change="loadAlerts"
        />
      </div>
    </el-card>

    <!-- 病例详情抽屉 -->
    <el-drawer v-model="drawerVisible" :title="current?.dx_name || ''" size="560px">
      <div v-if="current">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="病案号">{{ current.patient_no }}</el-descriptions-item>
          <el-descriptions-item label="科室">{{ current.dept_name }}</el-descriptions-item>
          <el-descriptions-item label="主要诊断">{{ current.dx_name }}</el-descriptions-item>
          <el-descriptions-item label="住院天数">{{ current.los_days }} 天</el-descriptions-item>
          <el-descriptions-item label="总费用">{{ fmt(current.total_cost) }} 元</el-descriptions-item>
          <el-descriptions-item label="离院方式">{{ current.discharge_way }}</el-descriptions-item>
          <el-descriptions-item label="出院日期">{{ current.discharge_date }}</el-descriptions-item>
          <el-descriptions-item label="性别/年龄">{{ current.gender }} / {{ current.age }}岁</el-descriptions-item>
          <el-descriptions-item label="异常类型" :span="2">
            <el-tag :type="alertTypeTag(current.alert_type)" size="small">{{ current.alert_type_name }}</el-tag>
          </el-descriptions-item>
        </el-descriptions>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { Download, Search } from '@element-plus/icons-vue'
import {
  getAnalyticsFilters,
  getQualitySummary,
  getQualityAlerts,
  getQualityTrends,
  type QualitySummary,
  type QualityAlertItem,
  type QualityTrendItem,
} from '@/api/medicalAnalytics'
import { exportToCsv } from '@/utils/export'

// ---------- 数据 ----------
const summaryLoading = ref(false)
const trendLoading = ref(false)
const loading = ref(false)
const summary = ref<QualitySummary | null>(null)
const trendData = ref<QualityTrendItem[]>([])
const items = ref<QualityAlertItem[]>([])
const months = ref<string[]>([])
const deptList = ref<Array<{ dept_code: string; dept_name: string; discharges: number }>>([])

const alertType = ref('all')
const monthKey = ref('')
const deptCode = ref('')
const keyword = ref('')
const page = ref(1)
const pageSize = ref(15)
const total = ref(0)

// ---------- KPI 卡片 ----------
const kpiCards = ref<Array<{ key: string; label: string; value: string; unit: string; colorClass: string }>>([])

function buildKpiCards(s: QualitySummary) {
  kpiCards.value = [
    { key: 'total', label: '总病例数', value: String(s.total_cases), unit: '例', colorClass: '' },
    { key: 'death', label: '死亡例数', value: String(s.death_count), unit: `(${s.death_rate}%)`, colorClass: 'kpi-warn' },
    { key: 'noncompliant', label: '非医嘱离院', value: String(s.noncompliant_count), unit: `(${s.noncompliant_rate}%)`, colorClass: 'kpi-warn' },
    { key: 'long_stay', label: '超长住院(≥60天)', value: String(s.long_stay_count), unit: `(${s.long_stay_rate}%)`, colorClass: 'kpi-warn' },
    { key: 'high_cost', label: '高额费用(>P90)', value: String(s.high_cost_count), unit: `(${s.high_cost_rate}%)`, colorClass: 'kpi-warn' },
    { key: 'replan', label: '再住院计划', value: String(s.replan_count), unit: `(${s.replan_rate}%)`, colorClass: 'kpi-warn' },
  ]
}

function fmt(v: number | null | undefined): string {
  if (v === null || v === undefined) return '-'
  return Number(v).toLocaleString('zh-CN')
}

function alertTypeTag(t: string): string {
  const map: Record<string, string> = {
    death: 'danger', noncompliant: 'warning', long_stay: 'danger',
    high_cost: 'warning', replan: 'info',
  }
  return map[t] || ''
}

// ---------- 加载 ----------
async function loadSummary() {
  summaryLoading.value = true
  try {
    summary.value = await getQualitySummary({ month_key: monthKey.value || undefined, dept_code: deptCode.value || undefined })
    buildKpiCards(summary.value)
  } catch { /* 拦截器已提示 */ } finally { summaryLoading.value = false }
}

async function loadTrends() {
  trendLoading.value = true
  try {
    const data = await getQualityTrends({ months: 6 })
    trendData.value = data.trends
    // 延迟渲染，确保 DOM 高度已正确计算
    setTimeout(() => renderTrendChart(), 50)
  } catch { /* 拦截器已提示 */ } finally { trendLoading.value = false }
}

async function loadAlerts() {
  loading.value = true
  try {
    const data = await getQualityAlerts({
      alert_type: alertType.value,
      month_key: monthKey.value || undefined,
      dept_code: deptCode.value || undefined,
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value || undefined,
    })
    items.value = data.items
    total.value = data.total
  } catch { /* 拦截器已提示 */ } finally { loading.value = false }
}

async function loadFilters() {
  const filters = await getAnalyticsFilters()
  months.value = filters.months
  deptList.value = filters.departments
}

// ---------- 图表 ----------
const trendRef = ref<HTMLDivElement>()
let trendChart: echarts.ECharts | null = null

function renderTrendChart() {
  if (!trendRef.value || !trendData.value.length) return
  if (trendChart) trendChart.dispose()
  trendChart = echarts.init(trendRef.value)
  const monthsArr = trendData.value.map((t) => t.month)
  trendChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['死亡', '非医嘱离院', '超长住院', '高额费用'], bottom: 0 },
    grid: { left: 50, right: 20, top: 24, bottom: 45 },
    xAxis: { type: 'category', data: monthsArr },
    yAxis: { type: 'value', name: '例数' },
    series: [
      { name: '死亡', type: 'line', data: trendData.value.map((t) => t.death_count), smooth: true, itemStyle: { color: '#F56C6C' } },
      { name: '非医嘱离院', type: 'line', data: trendData.value.map((t) => t.noncompliant_count), smooth: true, itemStyle: { color: '#E6A23C' } },
      { name: '超长住院', type: 'line', data: trendData.value.map((t) => t.long_stay_count), smooth: true, itemStyle: { color: '#409EFF' } },
      { name: '高额费用', type: 'line', data: trendData.value.map((t) => t.high_cost_count), smooth: true, itemStyle: { color: '#67C23A' } },
    ],
  }, true)
}

// ---------- 抽屉 ----------
const drawerVisible = ref(false)
const current = ref<QualityAlertItem | null>(null)

function openDetail(row: QualityAlertItem) {
  current.value = row
  drawerVisible.value = true
}

// ---------- 导出 ----------
function exportCsv() {
  exportToCsv(
    `质量异常_${alertType.value}_${monthKey.value || '全年'}_${new Date().toISOString().slice(0, 10)}`,
    [
      { key: 'patient_no', label: '病案号' },
      { key: 'dept_name', label: '科室' },
      { key: 'dx_name', label: '主要诊断' },
      { key: 'los_days', label: '住院天数' },
      { key: 'total_cost', label: '总费用' },
      { key: 'discharge_way', label: '离院方式' },
      { key: 'alert_type_name', label: '异常类型' },
      { key: 'discharge_date', label: '出院日期' },
      { key: 'gender', label: '性别' },
      { key: 'age', label: '年龄' },
    ],
    items.value as unknown as Array<Record<string, unknown>>,
  )
}

// ---------- 初始化 ----------
function onResize() { trendChart?.resize() }

onMounted(async () => {
  try {
    await Promise.all([loadFilters(), loadSummary(), loadTrends(), loadAlerts()])
  } catch { /* 拦截器已提示 */ }
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  trendChart?.dispose()
})
</script>

<style scoped>
.filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.filter-label {
  color: #606266;
  font-size: 13px;
}
.mt-md {
  margin-top: 14px;
}
.pager {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}
.card-header {
  font-weight: 600;
  font-size: 14px;
}
.chart-box {
  position: relative;
  min-height: 280px;
}
.chart {
  width: 100%;
  height: 280px;
}
.chart-box:has(.el-empty) .chart {
  display: none;
}
.kpi-card {
  text-align: center;
  transition: transform 0.15s, box-shadow 0.15s;
}
.kpi-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.12);
}
.kpi-label {
  font-size: 12px;
  color: #909399;
  margin-bottom: 6px;
}
.kpi-value {
  font-size: 24px;
  font-weight: 700;
  color: #1a73e8;
  line-height: 1.2;
}
.kpi-value.kpi-warn {
  color: #e6423e;
}
.kpi-unit {
  font-size: 12px;
  font-weight: 400;
  margin-left: 2px;
}
</style>
