<template>
  <div class="disease-group-page">
    <!-- 筛选区：月份 + 科室 + 关键词 + 排序 -->
    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <span class="filter-label">月份</span>
        <el-select v-model="monthKey" placeholder="全部月份" clearable style="width: 140px" @change="loadList">
          <el-option v-for="m in months" :key="m" :label="m" :value="m" />
        </el-select>
        <span class="filter-label">科室</span>
        <el-select v-model="deptCode" placeholder="全部科室" clearable filterable style="width: 180px" @change="deptCode=$event; page=1; loadList()">
          <el-option v-for="d in deptList" :key="d.dept_code" :label="`${d.dept_name}（${d.discharges}例）`" :value="d.dept_code" />
        </el-select>
        <el-input v-model="keyword" placeholder="诊断名称模糊搜索" clearable style="width: 200px" @keyup.enter="page=1; loadList()" @clear="page=1; loadList()" />
        <el-select v-model="sort" style="width: 160px" @change="sort=$event; page=1; loadList()">
          <el-option label="按病案数排序" value="case_count" />
          <el-option label="按平均住院日排序" value="avg_los" />
          <el-option label="按例均费用排序" value="avg_cost" />
          <el-option label="按死亡数排序" value="death_count" />
        </el-select>
        <el-button :icon="SortUp" circle @click="toggleOrder" />
        <el-button type="primary" :icon="Search" @click="loadList">查询</el-button>
        <el-button :icon="Download" @click="exportCsv">导出</el-button>
      </div>
    </el-card>

    <el-tabs v-model="activeTab" class="mt-md">
      <!-- 病组分析 -->
      <el-tab-pane label="病组分析" name="groups">
        <el-card shadow="never">
          <el-table v-loading="loading" :data="groups" stripe border @row-click="openDetail" @sort-change="onSortChange">
            <el-table-column type="index" label="序号" width="60" />
            <el-table-column label="DRG诊断" min-width="220">
              <template #default="{ row }">
                <div class="dx-name">{{ row.dx_name }}</div>
                <div class="dx-code">{{ row.dx_code }}</div>
              </template>
            </el-table-column>
            <el-table-column prop="case_count" label="病案数" width="90" sortable="custom" align="right" />
            <el-table-column prop="avg_los" label="例均住院日" width="110" sortable="custom" align="right">
              <template #default="{ row }">{{ fmt(row.avg_los) }}</template>
            </el-table-column>
            <el-table-column prop="avg_cost" label="例均费用(元)" width="120" sortable="custom" align="right">
              <template #default="{ row }">{{ fmt(row.avg_cost) }}</template>
            </el-table-column>
            <el-table-column prop="death_count" label="死亡数" width="90" sortable="custom" align="right">
              <template #default="{ row }">
                <span :class="{ 'text-danger': row.death_count > 0 }">{{ row.death_count }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="death_rate" label="死亡率" width="100" align="right">
              <template #default="{ row }">{{ fmt(row.death_rate) }}%</template>
            </el-table-column>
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
              :page-sizes="[15, 20, 50, 100]"
              layout="total, sizes, prev, pager, next, jumper"
              background
              @size-change="loadList"
              @current-change="loadList"
            />
          </div>
        </el-card>
      </el-tab-pane>

      <!-- 入组推理 -->
      <el-tab-pane label="入组推理" name="inference">
        <el-card shadow="never">
          <div class="inference-bar">
            <el-input v-model="infName" placeholder="输入诊断名称，如：脑梗死" clearable style="width: 260px" @keyup.enter="runInference" />
            <el-input v-model="infCode" placeholder="或输入诊断编码（可选）" clearable style="width: 200px" @keyup.enter="runInference" />
            <el-button type="primary" :icon="Search" @click="runInference">推理</el-button>
          </div>
          <el-alert
            class="mt-sm"
            type="info"
            :closable="false"
            title="说明：本功能为 DRG 入组推理建议（按诊断名称与目录模糊匹配），非精确分组器，正式入组结果以医保结算为准。"
          />
          <el-table v-loading="infLoading" :data="infMatches" stripe border class="mt-md">
            <el-table-column prop="drg_code" label="DRG编码" width="100" />
            <el-table-column prop="drg_name" label="DRG名称" min-width="200" />
            <el-table-column prop="adrg_code" label="ADRG" width="80" />
            <el-table-column prop="mdc_code" label="MDC" width="80" />
            <el-table-column prop="mdc_name" label="MDC名称" width="160" />
            <el-table-column prop="specialty" label="专业" width="100" />
            <el-table-column prop="match_reason" label="匹配原因" min-width="180" />
          </el-table>
          <el-empty v-if="infMessage && !infMatches.length" :description="infMessage" />
        </el-card>
      </el-tab-pane>
    </el-tabs>

    <!-- 病组详情抽屉 -->
    <el-drawer v-model="drawerVisible" :title="detail ? detail.dx_name : ''" size="560px">
      <div v-if="detail" v-loading="detailLoading">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="编码">{{ detail.dx_code }}</el-descriptions-item>
          <el-descriptions-item label="病案数">{{ detail.case_count }}</el-descriptions-item>
          <el-descriptions-item label="例均住院日">{{ fmt(detail.avg_los) }} 天</el-descriptions-item>
          <el-descriptions-item label="例均费用">{{ fmt(detail.avg_cost) }} 元</el-descriptions-item>
          <el-descriptions-item label="死亡数">
            <span :class="{ 'text-danger': detail.death_count > 0 }">{{ detail.death_count }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="手术数">{{ detail.surgery_count }}</el-descriptions-item>
        </el-descriptions>
        <div class="mt-md">
          <div class="card-header">月度趋势（病案数 / 例均费用）</div>
          <div ref="detailTrendRef" class="chart"></div>
        </div>
        <el-row :gutter="12" class="mt-md">
          <el-col :span="12">
            <div class="card-header">科室分布</div>
            <div ref="detailDeptRef" class="chart"></div>
          </el-col>
          <el-col :span="12">
            <div class="card-header">费用构成</div>
            <div ref="detailCostRef" class="chart"></div>
          </el-col>
        </el-row>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import { Download, Search, SortUp } from '@element-plus/icons-vue'
import {
  getAnalyticsFilters,
  getDiseaseGroups,
  getDiseaseGroupDetail,
  getDrgInference,
  type DiseaseGroupItem,
  type DiseaseGroupDetail,
  type DrgMatchItem,
} from '@/api/medicalAnalytics'
import { exportToCsv } from '@/utils/export'

// ---------- 筛选 ----------
const months = ref<string[]>([])
const deptList = ref<Array<{ dept_code: string; dept_name: string; discharges: number }>>([])
const monthKey = ref('')
const deptCode = ref('')
const keyword = ref('')
const sort = ref('case_count')
const order = ref<'asc' | 'desc'>('desc')
const page = ref(1)
const pageSize = ref(15)
const total = ref(0)

// ---------- 数据 ----------
const loading = ref(false)
const groups = ref<DiseaseGroupItem[]>([])
const activeTab = ref('groups')

function fmt(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: digits })
}

function toggleOrder() {
  order.value = order.value === 'desc' ? 'asc' : 'desc'
  loadList()
}

function onSortChange({ prop, order: o }: { prop: string; order: string | null }) {
  if (!prop || !o) return
  sort.value = prop
  order.value = o === 'ascending' ? 'asc' : 'desc'
  loadList()
}

async function loadList() {
  loading.value = true
  try {
    const data = await getDiseaseGroups({
      month_key: monthKey.value || undefined,
      dept_code: deptCode.value || undefined,
      keyword: keyword.value || undefined,
      page: page.value,
      page_size: pageSize.value,
      sort: sort.value,
      order: order.value,
    })
    groups.value = data.items
    total.value = data.total
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

function exportCsv() {
  exportToCsv(
    `病组分析_${monthKey.value || '全年'}_${new Date().toISOString().slice(0, 10)}`,
    [
      { key: 'dx_code', label: 'DRG编码' },
      { key: 'dx_name', label: '诊断名称' },
      { key: 'case_count', label: '病案数' },
      { key: 'avg_los', label: '例均住院日' },
      { key: 'avg_cost', label: '例均费用' },
      { key: 'death_count', label: '死亡数' },
      { key: 'death_rate', label: '死亡率%' },
      { key: 'surgery_count', label: '手术数' },
      { key: 'dept_count', label: '涉及科室' },
    ],
    groups.value as unknown as Array<Record<string, unknown>>,
  )
}

// ---------- 详情抽屉 ----------
const drawerVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<DiseaseGroupDetail | null>(null)
const detailTrendRef = ref<HTMLDivElement>()
const detailDeptRef = ref<HTMLDivElement>()
const detailCostRef = ref<HTMLDivElement>()
let trendChart: echarts.ECharts | null = null
let deptChart: echarts.ECharts | null = null
let costChart: echarts.ECharts | null = null

async function openDetail(row: DiseaseGroupItem) {
  drawerVisible.value = true
  detailLoading.value = true
  try {
    detail.value = await getDiseaseGroupDetail(row.dx_code)
    // 等待 v-if="detail" 的 DOM 挂载后再初始化图表，否则 ref 为空导致图表不渲染
    await nextTick()
    renderDetailCharts()
  } catch {
    /* 拦截器已提示 */
  } finally {
    detailLoading.value = false
  }
}

async function renderDetailCharts() {
  const d = detail.value
  if (!d) return
  // 月度趋势（双轴：病案数柱 + 例均费用线）
  const monthsArr = d.monthly.map((m) => m.month)
  if (trendChart) trendChart.dispose()
  trendChart = echarts.init(detailTrendRef.value!)
  trendChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['病案数', '例均费用'] },
    grid: { left: 48, right: 60, top: 36, bottom: 28 },
    xAxis: { type: 'category', data: monthsArr },
    yAxis: [
      { type: 'value', name: '病案数' },
      { type: 'value', name: '费用(元)' },
    ],
    series: [
      { name: '病案数', type: 'bar', data: d.monthly.map((m) => m.case_count), itemStyle: { color: '#409EFF' } },
      { name: '例均费用', type: 'line', yAxisIndex: 1, data: d.monthly.map((m) => m.avg_cost), itemStyle: { color: '#F56C6C' } },
    ],
  })
  // 科室分布（横向条形）
  if (deptChart) deptChart.dispose()
  deptChart = echarts.init(detailDeptRef.value!)
  const deptTop = d.dept_distribution.slice(0, 10).reverse()
  deptChart.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 70, right: 24, top: 12, bottom: 24 },
    xAxis: { type: 'value' },
    yAxis: { type: 'category', data: deptTop.map((x) => x.dept_name) },
    series: [{ type: 'bar', data: deptTop.map((x) => x.case_count), itemStyle: { color: '#67C23A' }, label: { show: true, position: 'right' } }],
  })
  // 费用构成（饼图）
  if (costChart) costChart.dispose()
  costChart = echarts.init(detailCostRef.value!)
  const costData = d.cost_breakdown.filter((c) => c.value !== null && c.value > 0)
  costChart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: {c} 元 ({d}%)' },
    legend: { type: 'scroll', orient: 'vertical', right: 0, top: 'center' },
    series: [
      {
        type: 'pie',
        radius: ['35%', '65%'],
        center: ['38%', '50%'],
        data: costData.map((c) => ({ name: c.name, value: c.value })),
        label: { show: false },
      },
    ],
  })
}

// ---------- 入组推理 ----------
const infName = ref('')
const infCode = ref('')
const infLoading = ref(false)
const infMatches = ref<DrgMatchItem[]>([])
const infMessage = ref('')

async function runInference() {
  if (!infName.value.trim() && !infCode.value.trim()) {
    ElMessage.warning('请输入诊断编码或名称')
    return
  }
  infLoading.value = true
  try {
    const data = await getDrgInference({
      diagnosis_name: infName.value.trim() || undefined,
      diagnosis_code: infCode.value.trim() || undefined,
      limit: 20,
    })
    infMatches.value = data.matched
    infMessage.value = data.message
  } catch {
    /* 拦截器已提示 */
  } finally {
    infLoading.value = false
  }
}

// ---------- 初始化 ----------
async function loadFilters() {
  const filters = await getAnalyticsFilters()
  months.value = filters.months
  deptList.value = filters.departments
}

function onResize() {
  trendChart?.resize()
  deptChart?.resize()
  costChart?.resize()
}

onMounted(async () => {
  try {
    await loadFilters()
    await loadList()
  } catch {
    /* 拦截器已提示 */
  }
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  trendChart?.dispose()
  deptChart?.dispose()
  costChart?.dispose()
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
.mt-sm {
  margin-top: 10px;
}
.pager {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}
.inference-bar {
  display: flex;
  align-items: center;
  gap: 10px;
}
.dx-name {
  font-weight: 500;
}
.dx-code {
  color: #909399;
  font-size: 12px;
}
.text-danger {
  color: #f56c6c;
  font-weight: 600;
}
.card-header {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}
.chart {
  width: 100%;
  height: 260px;
}
</style>
