<template>
  <div class="record-qc-page">
    <!-- 统计卡片区 -->
    <el-row :gutter="16" v-loading="statsLoading">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-purple">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(139,92,246,0.12)">
              <el-icon :size="28" color="#8b5cf6"><DocumentChecked /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#8b5cf6">{{ stats?.overall?.total ?? 0 }}</div>
              <div class="stat-label">质控任务总数</div>
            </div>
          </div>
          <div class="stat-sub">覆盖全部科室</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-green">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(16,185,129,0.12)">
              <el-icon :size="28" color="#10b981"><Trophy /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#10b981">{{ excellentRate }}%</div>
              <div class="stat-label">优秀率</div>
            </div>
          </div>
          <div class="stat-sub">优秀 {{ stats?.overall?.excellent ?? 0 }} · 合格 {{ stats?.overall?.qualified ?? 0 }} · 需整改 {{ stats?.overall?.need_fix ?? 0 }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-blue">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(59,130,246,0.12)">
              <el-icon :size="28" color="#3b82f6"><DataAnalysis /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#3b82f6">{{ stats?.overall?.avg_score ?? 0 }}</div>
              <div class="stat-label">平均内涵评分</div>
            </div>
          </div>
          <div class="stat-sub">四维度加权</div>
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
              <div class="stat-label">缺陷总数</div>
            </div>
          </div>
          <div class="stat-sub">需整改 {{ stats?.overall?.need_fix ?? 0 }} 份</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表区 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="8">
        <el-card shadow="never">
          <template #header><span class="card-title">内涵质量维度雷达</span></template>
          <div ref="radarRef" class="chart-box chart-sm"></div>
          <el-empty v-if="!radarLoaded && !statsLoading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header><span class="card-title">质控结果分布</span></template>
          <div ref="pieRef" class="chart-box chart-sm"></div>
          <el-empty v-if="!pieLoaded && !statsLoading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header><span class="card-title">各科室内涵评分</span></template>
          <div ref="barRef" class="chart-box chart-sm"></div>
          <el-empty v-if="!barLoaded && !statsLoading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 筛选区 -->
    <el-card shadow="never" class="mt-md">
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="科室">
          <el-select v-model="filters.dept_id" placeholder="全部科室" clearable filterable style="width:160px" @change="handleFilterChange">
            <el-option v-for="d in deptList" :key="d.id" :label="d.dept_name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="质控类型">
          <el-select v-model="filters.qc_type" placeholder="全部类型" clearable style="width:140px" @change="handleFilterChange">
            <el-option label="常规质控" value="常规质控" />
            <el-option label="专项质控" value="专项质控" />
            <el-option label="重点质控" value="重点质控" />
            <el-option label="随机抽查" value="随机抽查" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部状态" clearable style="width:120px" @change="handleFilterChange">
            <el-option label="优秀" value="优秀" />
            <el-option label="合格" value="合格" />
            <el-option label="需整改" value="需整改" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" placeholder="患者姓名" clearable style="width:150px" @keyup.enter="handleFilterChange" @clear="handleFilterChange" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleFilterChange">查询</el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 数据表格 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>病历内涵质控明细（{{ total }} 条）</span>
        </div>
      </template>
      <el-table
        v-loading="loading"
        :data="cases"
        stripe
        border
        style="width:100%"
        :row-class-name="rowClassName"
        @sort-change="handleSortChange"
      >
        <el-table-column type="index" label="序号" width="55" :index="(idx: number) => (page - 1) * pageSize + idx + 1" />
        <el-table-column prop="patient_name" label="患者" width="80" />
        <el-table-column prop="dept_name" label="科室" width="100" />
        <el-table-column prop="record_type" label="病历类型" width="100">
          <template #default="{ row }">
            <el-tag size="small" type="info">{{ row.record_type }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="score" label="综合评分" width="110" sortable="custom">
          <template #default="{ row }">
            <div style="display:flex;align-items:center;gap:6px">
              <el-progress :percentage="row.score" :color="scoreColor(row.score)" :stroke-width="8" style="flex:1" />
              <span :style="{ color: scoreColor(row.score), fontWeight:600, fontSize:12 }">{{ row.score }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="diagnosis_logic" label="诊断逻辑" width="90" sortable="custom">
          <template #default="{ row }">
            <span :style="{ color: scoreColor(row.diagnosis_logic), fontWeight:600 }">{{ row.diagnosis_logic }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="treatment_rationality" label="治疗合理性" width="100" sortable="custom">
          <template #default="{ row }">
            <span :style="{ color: scoreColor(row.treatment_rationality), fontWeight:600 }">{{ row.treatment_rationality }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="record_timeliness" label="记录及时性" width="100" sortable="custom">
          <template #default="{ row }">
            <span :style="{ color: scoreColor(row.record_timeliness), fontWeight:600 }">{{ row.record_timeliness }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="logic_consistency" label="逻辑一致性" width="100" sortable="custom">
          <template #default="{ row }">
            <span :style="{ color: scoreColor(row.logic_consistency), fontWeight:600 }">{{ row.logic_consistency }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="85">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="defects" label="缺陷" width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.defects" style="color:#ef4444;font-size:12px">{{ row.defects }}</span>
            <span v-else style="color:#94a3b8;font-size:12px">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="qc_person" label="质控员" width="80" />
        <el-table-column prop="qc_date" label="日期" width="100" sortable="custom" />
        <el-table-column label="操作" width="60" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openDrawer(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-if="total > 0"
        style="margin-top:16px;justify-content:flex-end"
        layout="total, sizes, prev, pager, next, jumper"
        :total="total"
        :current-page="page"
        :page-size="pageSize"
        :page-sizes="[15, 20, 50]"
        @current-change="handlePageChange"
        @size-change="handleSizeChange"
      />

      <el-empty v-else-if="!loading" description="暂无内涵质控数据" :image-size="80" />
    </el-card>

    <!-- 详情抽屉 -->
    <el-drawer v-model="drawerVisible" :title="`病例详情 - ${drawerRow?.patient_name || ''}`" size="480px" destroy-on-close>
      <template v-if="drawerRow">
        <el-descriptions :column="2" border size="medium">
          <el-descriptions-item label="患者姓名">{{ drawerRow.patient_name }}</el-descriptions-item>
          <el-descriptions-item label="所属科室">{{ drawerRow.dept_name }}</el-descriptions-item>
          <el-descriptions-item label="病历类型">{{ drawerRow.record_type }}</el-descriptions-item>
          <el-descriptions-item label="质控类型">{{ drawerRow.qc_type }}</el-descriptions-item>
          <el-descriptions-item label="质控日期">{{ drawerRow.qc_date }}</el-descriptions-item>
          <el-descriptions-item label="质控员">{{ drawerRow.qc_person || '-' }}</el-descriptions-item>
          <el-descriptions-item label="综合评分">
            <el-progress :percentage="drawerRow.score" :color="scoreColor(drawerRow.score)" :show-text="true" :text-inside="true" :stroke-width="18" style="width:80%" />
          </el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="statusType(drawerRow.status)">{{ drawerRow.status }}</el-tag>
          </el-descriptions-item>
        </el-descriptions>

        <el-divider content-position="left">四维度评分详情</el-divider>
        <el-row :gutter="12">
          <el-col :span="12" v-for="dim in dimensions" :key="dim.key">
            <el-card shadow="hover" class="dim-card" :body-style="{ padding: '12px 16px' }">
              <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px">
                <span style="font-size:13px;color:#64748b">{{ dim.label }}</span>
                <span :style="{ fontSize:18, fontWeight:700, color: dim.color }">{{ (drawerRow as Record<string, any>)[dim.key] }}</span>
              </div>
              <el-progress :percentage="(drawerRow as Record<string, any>)[dim.key]" :color="dim.color" :show-text="false" :stroke-width="6" />
            </el-card>
          </el-col>
        </el-row>

        <el-divider content-position="left">缺陷描述</el-divider>
        <div v-if="drawerRow.defects" style="padding:8px 12px;background:#fef2f2;border-radius:6px;color:#ef4444;font-size:13px">
          {{ drawerRow.defects }}
        </div>
        <div v-else style="color:#94a3b8;font-size:13px">无缺陷</div>
      </template>
      <el-empty v-else description="暂无数据" :image-size="60" />
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, onUnmounted, computed, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { DocumentChecked, Trophy, DataAnalysis, Warning } from '@element-plus/icons-vue'
import { getRecordQCStats, getRecordQCCases, type RecordQCStats, type RecordQCCase } from '@/api/recordQc'
import { listDepartmentsFlat } from '@/api/department'
import type { FormInstance } from 'element-plus'

// ==================== 状态 ====================
const statsLoading = ref(false)
const loading = ref(false)
const stats = ref<RecordQCStats | null>(null)
const cases = ref<RecordQCCase[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)

const filters = reactive({
  dept_id: null as number | null,
  qc_type: '' as string,
  status: '' as string,
  keyword: '' as string,
})

const sortField = ref('qc_date')
const sortOrder = ref('DESC')

const drawerVisible = ref(false)
const drawerRow = ref<RecordQCCase | null>(null)
const deptList = ref<any[]>([])

// 图表引用
const radarRef = ref<HTMLElement>()
const pieRef = ref<HTMLElement>()
const barRef = ref<HTMLElement>()
const radarChart = ref<echarts.ECharts | null>(null)
const pieChart = ref<echarts.ECharts | null>(null)
const barChart = ref<echarts.ECharts | null>(null)
const radarLoaded = ref(false)
const pieLoaded = ref(false)
const barLoaded = ref(false)

const dimensions = [
  { key: 'diagnosis_logic', label: '诊断逻辑', color: '#3b82f6' },
  { key: 'treatment_rationality', label: '治疗合理性', color: '#10b981' },
  { key: 'record_timeliness', label: '记录及时性', color: '#f59e0b' },
  { key: 'logic_consistency', label: '逻辑一致性', color: '#8b5cf6' },
]

const excellentRate = computed(() => {
  if (!stats.value?.overall?.total) return 0
  return Math.round((stats.value.overall.excellent / stats.value.overall.total) * 100)
})

// ==================== 工具函数 ====================
function scoreColor(score: number): string {
  if (score >= 90) return '#10b981'
  if (score >= 80) return '#f59e0b'
  return '#ef4444'
}

function statusType(status: string): 'success' | 'warning' | 'danger' {
  if (status === '优秀') return 'success'
  if (status === '合格') return 'warning'
  return 'danger'
}

function rowClassName({ row }: { row: RecordQCCase }) {
  return row.score < 80 ? 'row-alert' : ''
}

// ==================== 数据加载 ====================
async function loadStats() {
  statsLoading.value = true
  try {
    const res = await getRecordQCStats({
      dept_id: filters.dept_id ?? undefined,
      qc_type: filters.qc_type || undefined,
      status: filters.status || undefined,
    })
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
    const res = await getRecordQCCases({
      page: page.value,
      page_size: pageSize.value,
      dept_id: filters.dept_id ?? undefined,
      qc_type: filters.qc_type || undefined,
      status: filters.status || undefined,
      keyword: filters.keyword || undefined,
      sort_field: sortField.value,
      sort_order: sortOrder.value,
    })
    cases.value = res.data
    total.value = res.total
  } finally {
    loading.value = false
  }
}

async function loadDepartments() {
  try {
    const res = await listDepartmentsFlat()
    deptList.value = res || []
  } catch {
    // 忽略
  }
}

// ==================== 图表渲染 ====================
function renderCharts() {
  const ov = stats.value?.overall || ({} as Record<string, number>)
  const deptStats = stats.value?.dept_stats || []

  // 雷达图
  if (radarRef.value) {
    if (!radarChart.value) radarChart.value = echarts.init(radarRef.value)
    radarChart.value.setOption({
      tooltip: { trigger: 'item' },
      radar: {
        indicator: dimensions.map(d => ({ name: d.label, max: 100 })),
        shape: 'polygon',
        splitNumber: 4,
        axisName: { color: '#64748b', fontSize: 12 },
        splitArea: { areaStyle: { color: ['rgba(139,92,246,0.02)', 'rgba(139,92,246,0.04)', 'rgba(139,92,246,0.06)', 'rgba(139,92,246,0.08)'] } },
        splitLine: { lineStyle: { color: '#e2e8f0' } },
        axisLine: { lineStyle: { color: '#e2e8f0' } },
      },
      series: [{
        type: 'radar',
        data: [{
          value: [
            Math.round((ov.avg_diag || 0) * 10) / 10,
            Math.round((ov.avg_treat || 0) * 10) / 10,
            Math.round((ov.avg_time || 0) * 10) / 10,
            Math.round((ov.avg_logic || 0) * 10) / 10,
          ],
          name: '内涵质量',
          areaStyle: { color: 'rgba(139, 92, 246, 0.15)' },
          lineStyle: { color: '#8b5cf6', width: 2 },
          itemStyle: { color: '#8b5cf6' },
        }],
      }],
    })
    radarLoaded.value = true
  }

  // 饼图
  if (pieRef.value) {
    if (!pieChart.value) pieChart.value = echarts.init(pieRef.value)
    pieChart.value.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: 0, left: 'center', textStyle: { fontSize: 12, color: '#64748b' } },
      series: [{
        type: 'pie',
        radius: ['45%', '70%'],
        center: ['50%', '42%'],
        itemStyle: { borderRadius: 8, borderColor: '#fff', borderWidth: 3 },
        label: { show: false },
        emphasis: { label: { show: true, fontSize: 14, fontWeight: 'bold' } },
        data: [
          { name: '优秀', value: ov.excellent, itemStyle: { color: '#10b981' } },
          { name: '合格', value: ov.qualified, itemStyle: { color: '#3b82f6' } },
          { name: '需整改', value: ov.need_fix, itemStyle: { color: '#ef4444' } },
        ],
      }],
    })
    pieLoaded.value = true
  }

  // 科室柱图
  if (barRef.value && deptStats.length > 0) {
    if (!barChart.value) barChart.value = echarts.init(barRef.value)
    barChart.value.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
      xAxis: { type: 'value', max: 100, splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLine: { lineStyle: { color: '#e2e8f0' } }, axisLabel: { color: '#64748b' } },
      yAxis: { type: 'category', data: deptStats.map((d: any) => d.dept_name), axisLabel: { fontSize: 11, color: '#64748b' } },
      series: [{
        name: '平均分',
        type: 'bar',
        barWidth: '50%',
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
}

// ==================== 事件处理 ====================
function handleFilterChange() {
  page.value = 1
  loadStats()
  loadCases()
}

function handleReset() {
  filters.dept_id = null
  filters.qc_type = ''
  filters.status = ''
  filters.keyword = ''
  page.value = 1
  loadStats()
  loadCases()
}

function handlePageChange(newPage: number) {
  page.value = newPage
  loadCases()
}

function handleSizeChange(newSize: number) {
  pageSize.value = newSize
  page.value = 1
  loadCases()
}

function handleSortChange({ prop, order }: { prop: string; order: string }) {
  sortField.value = prop || 'qc_date'
  sortOrder.value = order === 'ascending' ? 'ASC' : 'DESC'
  loadCases()
}

function openDrawer(row: RecordQCCase) {
  drawerRow.value = row
  drawerVisible.value = true
}

// ==================== 生命周期 ====================
onMounted(async () => {
  await Promise.all([loadStats(), loadCases(), loadDepartments()])
  window.addEventListener('resize', handleResize)
})

function handleResize() {
  radarChart.value?.resize()
  pieChart.value?.resize()
  barChart.value?.resize()
}

// 监听 stats 变化重新渲染图表
watch(() => stats.value?.overall?.total, () => {
  nextTick(() => renderCharts())
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  radarChart.value?.dispose(); radarChart.value = null
  pieChart.value?.dispose(); pieChart.value = null
  barChart.value?.dispose(); barChart.value = null
})
</script>

<style scoped>
.record-qc-page {
  padding: 0;
}

.mt-md {
  margin-top: 16px;
}

/* 统计卡片 */
.stat-card {
  border-radius: 10px;
  overflow: hidden;
  transition: transform 0.2s, box-shadow 0.2s;
}
.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(0,0,0,0.12) !important;
}
.stat-card-inner {
  display: flex;
  align-items: center;
  gap: 14px;
}
.stat-icon {
  width: 52px;
  height: 52px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.stat-info {
  flex: 1;
  min-width: 0;
}
.stat-value {
  font-size: 26px;
  font-weight: 700;
  line-height: 1.2;
}
.stat-label {
  font-size: 12px;
  color: #94a3b8;
  margin-top: 2px;
}
.stat-sub {
  font-size: 11px;
  color: #cbd5e1;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid #f1f5f9;
}

/* 图表 */
.chart-box {
  width: 100%;
  height: 240px;
}
.chart-sm {
  height: 220px;
}

/* 卡片标题 */
.card-title {
  font-size: 14px;
  font-weight: 600;
  color: #1e293b;
}
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

/* 筛选表单 */
.filter-form {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
}

/* 表格异常行 */
:deep(.row-alert) {
  background-color: #fef2f2 !important;
}
:deep(.row-alert:hover > td) {
  background-color: #fee2e2 !important;
}

/* 维度卡片 */
.dim-card {
  border-radius: 8px;
  margin-bottom: 8px;
}
</style>
