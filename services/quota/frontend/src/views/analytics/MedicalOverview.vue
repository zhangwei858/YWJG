<template>
  <div class="medical-overview">
    <!-- 筛选区：月份范围 + 科室 -->
    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <span class="filter-label">统计范围</span>
        <el-date-picker
          v-model="monthRange"
          type="monthrange"
          range-separator="至"
          start-placeholder="起始月份"
          end-placeholder="结束月份"
          value-format="YYYY-MM"
          :clearable="true"
          style="width: 280px"
          @change="loadOverview"
        />
        <el-select
          v-model="deptCode"
          placeholder="全部科室"
          clearable
          filterable
          style="width: 200px"
          @change="loadOverview"
        >
          <el-option
            v-for="d in deptList"
            :key="d.dept_code"
            :label="`${d.dept_name}（${d.discharges}例）`"
            :value="d.dept_code"
          />
        </el-select>
        <el-button :icon="Refresh" circle @click="loadOverview" />
      </div>
    </el-card>

    <!-- KPI 卡片行 -->
    <el-row :gutter="12" class="mt-md" v-loading="loading">
      <el-col :span="4" v-for="k in kpiCards" :key="k.key">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-label">{{ k.label }}</div>
          <div class="kpi-value" :class="k.colorClass">
            {{ formatKpi(k) }}
            <span class="kpi-unit">{{ k.unit }}</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 中部图表区：月度趋势 + 费用趋势 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="12">
        <el-card shadow="never">
          <template #header>
            <div class="card-header"><span>月度趋势（出院人次 / 平均住院日）</span></div>
          </template>
          <div class="chart-box">
            <div ref="trendRef" class="chart"></div>
            <el-empty v-if="!monthlyTrend.length && !loading" description="暂无数据" :image-size="60" />
          </div>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="never">
          <template #header>
            <div class="card-header"><span>例均费用趋势（元）</span></div>
          </template>
          <div class="chart-box">
            <div ref="costRef" class="chart"></div>
            <el-empty v-if="!monthlyTrend.length && !loading" description="暂无数据" :image-size="60" />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 底部：付费方式 / 入院途径 / 科室出院量 Top10 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="8">
        <el-card shadow="never">
          <template #header>
            <div class="card-header"><span>医疗付费方式占比</span></div>
          </template>
          <div class="chart-box">
            <div ref="payRef" class="chart"></div>
            <el-empty v-if="!payDistribution.length && !loading" description="暂无数据" :image-size="60" />
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header>
            <div class="card-header"><span>入院途径占比</span></div>
          </template>
          <div class="chart-box">
            <div ref="admissionRef" class="chart"></div>
            <el-empty v-if="!admissionDistribution.length && !loading" description="暂无数据" :image-size="60" />
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header>
            <div class="card-header"><span>科室出院量 Top10</span></div>
          </template>
          <div class="chart-box">
            <div ref="deptTopRef" class="chart"></div>
            <el-empty v-if="!deptTop10.length && !loading" description="暂无数据" :image-size="60" />
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { Refresh } from '@element-plus/icons-vue'
import {
  getAnalyticsOverview,
  getAnalyticsFilters,
  type AnalyticsOverview,
  type AnalyticsFilters,
} from '@/api/medicalAnalytics'

const loading = ref(false)
const overview = ref<AnalyticsOverview | null>(null)
const deptList = ref<AnalyticsFilters['departments']>([])
const monthRange = ref<[string, string] | null>(null)
const deptCode = ref<string>('')

// ==================== 筛选 ====================
function buildParams() {
  const params: { month_start?: string; month_end?: string; dept_code?: string } = {}
  if (monthRange.value?.[0]) params.month_start = monthRange.value[0]
  if (monthRange.value?.[1]) params.month_end = monthRange.value[1]
  if (deptCode.value) params.dept_code = deptCode.value
  return params
}

// ==================== KPI 卡片 ====================
const kpiCards = computed(() => {
  const k = overview.value?.kpi
  if (!k) return []
  return [
    { key: 'total_discharges', label: '出院人次', value: k.total_discharges, unit: '人次', colorClass: '' },
    { key: 'surgery_rate', label: '手术占比', value: k.surgery_rate, unit: '%', colorClass: '' },
    { key: 'avg_los', label: '平均住院日', value: k.avg_los, unit: '天', colorClass: '' },
    { key: 'avg_cost', label: '例均费用', value: k.avg_cost, unit: '元', colorClass: '' },
    { key: 'death_rate', label: '死亡率', value: k.death_rate, unit: '%', colorClass: 'kpi-warn' },
    { key: 'noncompliant_rate', label: '非医嘱离院率', value: k.noncompliant_rate, unit: '%', colorClass: 'kpi-warn' },
  ]
})

function formatKpi(k: { value: number | null }): string {
  if (k.value === null || k.value === undefined) return '-'
  return k.value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

// ==================== 图表数据 ====================
const monthlyTrend = computed(() => overview.value?.monthly_trend || [])
const payDistribution = computed(() => overview.value?.pay_distribution || [])
const admissionDistribution = computed(() => overview.value?.admission_distribution || [])
const deptTop10 = computed(() => deptList.value.slice(0, 10))

// ==================== 加载 ====================
async function loadOverview() {
  loading.value = true
  try {
    const [ov, filters] = await Promise.all([
      getAnalyticsOverview(buildParams()),
      getAnalyticsFilters(monthRange.value ? {
        month_start: monthRange.value[0],
        month_end: monthRange.value[1],
      } : undefined),
    ])
    overview.value = ov
    deptList.value = filters?.departments || []
  } finally {
    loading.value = false
    // 等 DOM 更新后再渲染图表，确保容器高度正确
    setTimeout(() => renderCharts(), 50)
  }
}

// ==================== 图表初始化 ====================
const trendRef = ref<HTMLElement>()
const costRef = ref<HTMLElement>()
const payRef = ref<HTMLElement>()
const admissionRef = ref<HTMLElement>()
const deptTopRef = ref<HTMLElement>()
const charts: echarts.ECharts[] = []

function initChart(el: HTMLElement): echarts.ECharts {
  const chart = echarts.init(el)
  charts.push(chart)
  return chart
}

function renderCharts() {
  renderTrend()
  renderCost()
  renderPay()
  renderAdmission()
  renderDeptTop()
}

function renderTrend() {
  const el = trendRef.value
  if (!el) return
  const chart = charts[0] || initChart(el)
  const months = monthlyTrend.value.map((p) => p.month)
  if (!months.length) {
    chart.clear()
    return
  }
  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['出院人次', '平均住院日'], bottom: 0 },
    grid: { left: 55, right: 60, top: 24, bottom: 45 },
    xAxis: { type: 'category', data: months, axisLabel: { rotate: 30 } },
    yAxis: [
      { type: 'value', name: '人次' },
      { type: 'value', name: '天', splitLine: { show: false } },
    ],
    series: [
      {
        name: '出院人次',
        type: 'bar',
        data: monthlyTrend.value.map((p) => p.discharges),
        itemStyle: { color: '#1A73E8' },
        barMaxWidth: 28,
      },
      {
        name: '平均住院日',
        type: 'line',
        yAxisIndex: 1,
        data: monthlyTrend.value.map((p) => p.avg_los),
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 3, color: '#00A870' },
        itemStyle: { color: '#00A870' },
      },
    ],
  }, true)
}

function renderCost() {
  const el = costRef.value
  if (!el) return
  const chart = charts[1] || initChart(el)
  const months = monthlyTrend.value.map((p) => p.month)
  if (!months.length) {
    chart.clear()
    return
  }
  chart.setOption({
    tooltip: { trigger: 'axis', valueFormatter: (v: unknown) => `${Number(v).toLocaleString()} 元` },
    grid: { left: 70, right: 20, top: 24, bottom: 45 },
    xAxis: { type: 'category', data: months, axisLabel: { rotate: 30 } },
    yAxis: { type: 'value', name: '元', axisLabel: { formatter: (v: number) => (v >= 10000 ? `${(v / 10000).toFixed(1)}万` : `${v}`) } },
    series: [
      {
        name: '例均费用',
        type: 'bar',
        data: monthlyTrend.value.map((p) => p.avg_cost),
        itemStyle: { color: '#FAAD14', borderRadius: [4, 4, 0, 0] },
        barMaxWidth: 28,
      },
    ],
  }, true)
}

function renderPie(el: HTMLElement | undefined, index: number, data: Array<{ name: string; count: number }>) {
  if (!el) return
  const chart = charts[index] || initChart(el)
  if (!data.length) {
    chart.clear()
    return
  }
  chart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, type: 'scroll' },
    series: [
      {
        type: 'pie',
        radius: ['38%', '65%'],
        center: ['50%', '45%'],
        data: data.map((d) => ({ name: d.name, value: d.count })),
        label: { show: false },
        emphasis: { label: { show: true, fontWeight: 'bold' } },
      },
    ],
  }, true)
}

function renderPay() {
  renderPie(payRef.value, 2, payDistribution.value)
}

function renderAdmission() {
  renderPie(admissionRef.value, 3, admissionDistribution.value)
}

function renderDeptTop() {
  const el = deptTopRef.value
  if (!el) return
  const chart = charts[4] || initChart(el)
  const items = deptTop10.value
  if (!items.length) {
    chart.clear()
    return
  }
  const names = items.map((d) => d.dept_name).reverse()
  const values = items.map((d) => d.discharges).reverse()
  chart.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 90, right: 30, top: 10, bottom: 20 },
    xAxis: { type: 'value', name: '例' },
    yAxis: { type: 'category', data: names },
    series: [
      {
        type: 'bar',
        data: values,
        barMaxWidth: 16,
        itemStyle: { color: '#1A73E8', borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: 'right' },
      },
    ],
  }, true)
}

// ==================== resize 自适应 ====================
function onResize() {
  charts.forEach((c) => c.resize())
}

// ==================== 生命周期 ====================
onMounted(async () => {
  window.addEventListener('resize', onResize)
  await loadOverview()
  // loadOverview 内部已调用 setTimeout renderCharts，无需重复
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  charts.forEach((c) => c.dispose())
  charts.length = 0
})
</script>

<style scoped>
.filter-card :deep(.el-card__body) {
  padding: 14px 18px;
}
.filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
}
.filter-label {
  font-size: 14px;
  color: var(--text-secondary, #666);
}
.mt-md {
  margin-top: 16px;
}
.kpi-card {
  text-align: center;
  transition: transform 0.15s, box-shadow 0.15s;
}
.kpi-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.12);
}
.kpi-label {
  font-size: 13px;
  color: var(--text-secondary, #666);
  margin-bottom: 8px;
}
.kpi-value {
  font-size: 26px;
  font-weight: 700;
  color: #1a73e8;
  line-height: 1.2;
}
.kpi-value.kpi-warn {
  color: #e6423e;
}
.kpi-unit {
  font-size: 13px;
  font-weight: 400;
  margin-left: 2px;
}
.card-header {
  font-weight: 600;
  font-size: 14px;
}
.chart-box {
  position: relative;
  min-height: 300px;
}
.chart {
  width: 100%;
  height: 300px;
}
.chart-box:has(.el-empty) .chart {
  display: none;
}
</style>
