<template>
  <div class="homepage-qc-page">
    <!-- 统计卡片区 -->
    <el-row :gutter="16" v-loading="statsLoading">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-blue">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(59,130,246,0.12)">
              <el-icon :size="28" color="#3b82f6"><DocumentChecked /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#3b82f6">{{ stats?.overall?.total ?? 0 }}</div>
              <div class="stat-label">质控总数</div>
            </div>
          </div>
          <div class="stat-sub">覆盖全部科室</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-green">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(16,185,129,0.12)">
              <el-icon :size="28" color="#10b981"><Check /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#10b981">{{ gradeARate }}%</div>
              <div class="stat-label">甲级率</div>
            </div>
          </div>
          <div class="stat-sub">甲级 {{ stats?.overall?.grade_a ?? 0 }} · 乙级 {{ stats?.overall?.grade_b ?? 0 }} · 丙级 {{ stats?.overall?.grade_c ?? 0 }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-purple">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(139,92,246,0.12)">
              <el-icon :size="28" color="#8b5cf6"><DataAnalysis /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#8b5cf6">{{ stats?.overall?.avg_score ?? 0 }}</div>
              <div class="stat-label">平均评分</div>
            </div>
          </div>
          <div class="stat-sub">满分100分</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-red">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(239,68,68,0.12)">
              <el-icon :size="28" color="#ef4444"><Warning /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#ef4444">{{ stats?.overall?.total_defects ?? 0 }}</div>
              <div class="stat-label">总缺陷数</div>
            </div>
          </div>
          <div class="stat-sub">平均 {{ avgDefectsPerRecord }} 个/份</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表区 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="8">
        <el-card shadow="never">
          <template #header><span class="card-title">首页质量等级分布</span></template>
          <div ref="pieRef" class="chart-box"></div>
          <el-empty v-if="!pieLoaded && !statsLoading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header><span class="card-title">各科室平均评分</span></template>
          <div ref="barRef" class="chart-box"></div>
          <el-empty v-if="!barLoaded && !statsLoading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header><span class="card-title">质控类型分析</span></template>
          <div ref="typeRef" class="chart-box"></div>
          <el-empty v-if="!typeLoaded && !statsLoading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 筛选区 -->
    <el-card shadow="never" class="mt-md">
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="科室">
          <el-select v-model="filters.dept_id" placeholder="全部科室" clearable filterable style="width:160px" @change="handleFilter">
            <el-option v-for="d in deptList" :key="d.id" :label="d.dept_name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="质控类型">
          <el-select v-model="filters.qc_type" placeholder="全部类型" clearable style="width:140px" @change="handleFilter">
            <el-option label="入院首页" value="入院首页" />
            <el-option label="出院首页" value="出院首页" />
            <el-option label="转科首页" value="转科首页" />
            <el-option label="手术首页" value="手术首页" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部等级" clearable style="width:120px" @change="handleFilter">
            <el-option label="甲级" value="甲级" />
            <el-option label="乙级" value="乙级" />
            <el-option label="丙级" value="丙级" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" placeholder="患者/病案号" clearable style="width:160px" @keyup.enter="handleFilter" @clear="handleFilter" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleFilter">查询</el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 数据表格 -->
    <el-card shadow="never" class="mt-md">
      <template #header><span class="card-header">病案首页质控明细（{{ total }} 条）</span></template>
      <el-table v-loading="loading" :data="cases" stripe border size="small">
        <el-table-column type="index" label="序号" width="50" :index="(idx: number) => (page - 1) * pageSize + idx + 1" />
        <el-table-column prop="record_id" label="病案号" width="110">
          <template #default="{ row }"><el-tag size="small" type="info" effect="plain">{{ row.record_id }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="patient_name" label="患者" width="80" />
        <el-table-column prop="dept_name" label="科室" width="100" />
        <el-table-column prop="qc_type" label="质控类型" width="90">
          <template #default="{ row }"><el-tag size="small">{{ row.qc_type }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="score" label="评分" width="100">
          <template #default="{ row }">
            <div style="display:flex;align-items:center;gap:6px">
              <el-progress :percentage="row.score" :color="scoreColor(row.score)" :stroke-width="6" style="flex:1" />
              <span :style="{ color: scoreColor(row.score), fontWeight:600, fontSize:12 }">{{ row.score }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="等级" width="75">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="defect_count" label="缺陷数" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.defect_count > 0 ? 'danger' : 'success'" size="small">{{ row.defect_count }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="defects" label="缺陷描述" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.defects" style="color:#ef4444;font-size:12px">{{ row.defects }}</span>
            <span v-else style="color:#94a3b8;font-size:12px">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="checker" label="质控员" width="80" />
        <el-table-column prop="check_date" label="检查日期" width="100" />
      </el-table>
      <el-pagination
        v-if="total > 0"
        style="margin-top:12px;justify-content:flex-end"
        layout="total, sizes, prev, pager, next"
        :total="total"
        :current-page="page"
        :page-size="pageSize"
        :page-sizes="[10, 15, 20]"
        @current-change="handlePageChange"
        @size-change="handleSizeChange"
      />
      <el-empty v-else-if="!loading" description="暂无首页质控数据" :image-size="60" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, onUnmounted, computed, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { DocumentChecked, Check, DataAnalysis, Warning } from '@element-plus/icons-vue'
import { getHomepageQCStats, getHomepageQCCases, type HomepageQCStats, type HomepageQCCase } from '@/api/homepageQc'
import { listDepartmentsFlat } from '@/api/department'

const statsLoading = ref(false)
const loading = ref(false)
const stats = ref<HomepageQCStats | null>(null)
const cases = ref<HomepageQCCase[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(15)
const deptList = ref<any[]>([])

const filters = reactive({
  dept_id: null as number | null,
  qc_type: '' as string,
  status: '' as string,
  keyword: '' as string,
})

// 图表
const pieRef = ref<HTMLElement>()
const barRef = ref<HTMLElement>()
const typeRef = ref<HTMLElement>()
const pieChart = ref<echarts.ECharts | null>(null)
const barChart = ref<echarts.ECharts | null>(null)
const typeChart = ref<echarts.ECharts | null>(null)
const pieLoaded = ref(false)
const barLoaded = ref(false)
const typeLoaded = ref(false)

const gradeARate = computed(() => {
  if (!stats.value?.overall?.total) return 0
  return Math.round((stats.value.overall.grade_a / stats.value.overall.total) * 100)
})
const avgDefectsPerRecord = computed(() => {
  if (!stats.value?.overall?.total) return 0
  return (stats.value.overall.total_defects / stats.value.overall.total).toFixed(1)
})

function scoreColor(s: number) {
  if (s >= 90) return '#10b981'
  if (s >= 80) return '#f59e0b'
  return '#ef4444'
}
function statusType(s: string) {
  if (s === '甲级') return 'success'
  if (s === '乙级') return 'warning'
  return 'danger'
}

async function loadStats() {
  statsLoading.value = true
  try {
    const res = await getHomepageQCStats({ dept_id: filters.dept_id ?? undefined })
    stats.value = res
    await nextTick()
    renderCharts()
  } finally {
    statsLoading.value = false
  }
}

async function loadCases() {
  loading.value = true
  try {
    const res = await getHomepageQCCases({
      page: page.value,
      page_size: pageSize.value,
      dept_id: filters.dept_id ?? undefined,
      qc_type: filters.qc_type || undefined,
      status: filters.status || undefined,
      keyword: filters.keyword || undefined,
    })
    cases.value = res.data
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function renderCharts() {
  const ov = stats.value?.overall || ({} as Record<string, unknown>)
  const deptStats = stats.value?.dept_stats || []
  const typeStats = stats.value?.type_stats || []

  // 饼图
  if (pieRef.value && !pieLoaded.value) {
    pieChart.value = echarts.init(pieRef.value)
    pieChart.value.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: 0, left: 'center', textStyle: { fontSize: 12, color: '#64748b' } },
      series: [{
        type: 'pie', radius: ['45%', '70%'], center: ['50%', '42%'],
        itemStyle: { borderRadius: 8, borderColor: '#fff', borderWidth: 3 },
        label: { show: false },
        data: [
          { name: '甲级', value: ov.grade_a, itemStyle: { color: '#10b981' } },
          { name: '乙级', value: ov.grade_b, itemStyle: { color: '#f59e0b' } },
          { name: '丙级', value: ov.grade_c, itemStyle: { color: '#ef4444' } },
        ],
      }],
    })
    pieLoaded.value = true
  }

  // 科室柱图
  if (barRef.value && deptStats.length > 0 && !barLoaded.value) {
    barChart.value = echarts.init(barRef.value)
    barChart.value.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
      xAxis: { type: 'value', max: 100, splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
      yAxis: { type: 'category', data: deptStats.map((d: any) => d.dept_name), axisLabel: { fontSize: 11, color: '#64748b' } },
      series: [{
        name: '平均分', type: 'bar', barWidth: '50%',
        data: deptStats.map((d: any) => ({
          value: Math.round((d.avg_score || 0) * 10) / 10,
          itemStyle: {
            color: d.avg_score >= 90 ? { type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: '#34d399' }, { offset: 1, color: '#10b981' }] }
              : d.avg_score >= 80 ? { type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: '#fbbf24' }, { offset: 1, color: '#f59e0b' }] }
              : { type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: '#f87171' }, { offset: 1, color: '#ef4444' }] },
            borderRadius: [0, 6, 6, 0],
          },
        })),
        label: { show: true, position: 'right', formatter: '{c}', fontSize: 11, color: '#64748b' },
      }],
    })
    barLoaded.value = true
  }

  // 质控类型双轴图
  if (typeRef.value && typeStats.length > 0 && !typeLoaded.value) {
    typeChart.value = echarts.init(typeRef.value)
    typeChart.value.setOption({
      tooltip: { trigger: 'axis' },
      legend: { data: ['质控份数', '平均分'], bottom: 0 },
      grid: { left: '3%', right: '6%', bottom: '12%', top: '8%', containLabel: true },
      xAxis: { type: 'category', data: typeStats.map((t: any) => t.qc_type), axisLabel: { color: '#64748b' } },
      yAxis: [
        { type: 'value', name: '份数', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
        { type: 'value', name: '平均分', max: 100, splitLine: { show: false }, axisLabel: { color: '#64748b' } },
      ],
      series: [
        { name: '质控份数', type: 'bar', barWidth: '35%', data: typeStats.map((t: any) => t.count), itemStyle: { color: '#3b82f6', borderRadius: [6, 6, 0, 0] } },
        { name: '平均分', type: 'line', yAxisIndex: 1, smooth: true, data: typeStats.map((t: any) => Math.round((t.avg_score || 0) * 10) / 10), itemStyle: { color: '#8b5cf6' }, lineStyle: { width: 2 }, symbolSize: 7 },
      ],
    })
    typeLoaded.value = true
  }
}

function handleFilter() { page.value = 1; loadStats(); loadCases() }
function handleReset() {
  filters.dept_id = null; filters.qc_type = ''; filters.status = ''; filters.keyword = ''
  page.value = 1; loadStats(); loadCases()
}
function handlePageChange(newPage: number) { page.value = newPage; loadCases() }
function handleSizeChange(newSize: number) { pageSize.value = newSize; page.value = 1; loadCases() }

onMounted(async () => {
  await Promise.all([loadStats(), loadCases()])
  try {
    const res = await listDepartmentsFlat()
    deptList.value = res || []
  } catch { /* ignore */ }
  window.addEventListener('resize', handleResize)
})

function handleResize() {
  pieChart.value?.resize(); barChart.value?.resize(); typeChart.value?.resize()
}

watch(() => stats.value?.overall?.total, () => { nextTick(() => renderCharts()) })

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  pieChart.value?.dispose(); pieChart.value = null
  barChart.value?.dispose(); barChart.value = null
  typeChart.value?.dispose(); typeChart.value = null
})
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.chart-box { width: 100%; height: 240px; }
.card-title { font-size: 14px; font-weight: 600; color: #1e293b; }
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }
.filter-form { display: flex; flex-wrap: wrap; align-items: center; }
.stat-card { border-radius: 10px; overflow: hidden; transition: transform 0.2s; }
.stat-card:hover { transform: translateY(-2px); }
.stat-card-inner { display: flex; align-items: center; gap: 14px; }
.stat-icon { width: 52px; height: 52px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-info { flex: 1; min-width: 0; }
.stat-value { font-size: 26px; font-weight: 700; line-height: 1.2; }
.stat-label { font-size: 12px; color: #94a3b8; margin-top: 2px; }
.stat-sub { font-size: 11px; color: #cbd5e1; margin-top: 8px; padding-top: 8px; border-top: 1px solid #f1f5f9; }
</style>
