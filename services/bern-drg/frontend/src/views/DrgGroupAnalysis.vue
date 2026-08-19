<template>
  <div class="drg-group-analysis">
    <el-tabs v-model="activeTab">
      <!-- Tab 1：病组分析（原有功能） -->
      <el-tab-pane label="病组分析" name="groups">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>病组分析</span>
              <el-button size="small" @click="resetQuery">重置</el-button>
            </div>
          </template>

          <!-- 筛选区 -->
          <el-form :model="filters" inline class="filter-form">
            <el-form-item label="科室">
              <el-select v-model="filters.dept_id" placeholder="全部科室" clearable style="width:160px">
                <el-option v-for="d in deptList" :key="d.id" :label="d.dept_name" :value="d.id" />
              </el-select>
            </el-form-item>
            <el-form-item label="周期">
              <el-input v-model="filters.period" placeholder="YYYY-MM" style="width:130px" maxlength="7" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="loadData">查询</el-button>
            </el-form-item>
          </el-form>
        </el-card>

        <!-- Top10 费用对比图 -->
        <el-row :gutter="16" class="mt-md">
          <el-col :span="16">
            <el-card shadow="never">
              <template #header>
                <div class="card-header">
                  <span>Top 10 病组费用对比</span>
                </div>
              </template>
              <div ref="barChartRef" style="height: 320px" v-loading="chartLoading"></div>
            </el-card>
          </el-col>
          <el-col :span="8">
            <el-card shadow="never">
              <template #header>
                <div class="card-header">
                  <span>风险分布</span>
                </div>
              </template>
              <div ref="pieChartRef" style="height: 320px" v-loading="chartLoading"></div>
            </el-card>
          </el-col>
        </el-row>

        <!-- 列表 -->
        <el-card shadow="never" class="mt-md">
          <template #header>
            <div class="card-header">
              <span>病组列表</span>
              <span class="text-secondary">共 {{ total }} 条</span>
            </div>
          </template>
          <el-table :data="tableData" stripe v-loading="loading" size="small">
            <el-table-column prop="drg_code" label="DRG编码" width="110">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="goDetail(row.drg_code)">{{ row.drg_code }}</el-button>
              </template>
            </el-table-column>
            <el-table-column prop="drg_name" label="DRG名称" min-width="180" show-overflow-tooltip />
            <el-table-column prop="mdc_code" label="MDC" width="80" align="center" />
            <el-table-column prop="analysis_period" label="分析周期" width="100" align="center" />
            <el-table-column prop="case_count" label="病例数" width="80" align="right">
              <template #default="{ row }">
                <span class="num-bold">{{ row.case_count }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="avg_los" label="平均住院日" width="100" align="right">
              <template #default="{ row }">
                {{ row.avg_los != null ? row.avg_los.toFixed(1) : '-' }}
              </template>
            </el-table-column>
            <el-table-column prop="avg_cost" label="平均费用" width="110" align="right">
              <template #default="{ row }">
                {{ row.avg_cost != null ? row.avg_cost.toLocaleString() : '-' }}
              </template>
            </el-table-column>
            <el-table-column prop="deviation_rate" label="偏差率" width="90" align="right">
              <template #default="{ row }">
                <el-tag
                  v-if="row.deviation_rate != null"
                  :type="row.deviation_rate > 80 || row.deviation_rate < 20 ? 'danger' : 'info'"
                  size="small"
                >
                  {{ row.deviation_rate.toFixed(1) }}%
                </el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column prop="risk_level_name" label="风险等级" width="90" align="center">
              <template #default="{ row }">
                <el-tag :type="riskTag(row.risk_level)" size="small">{{ row.risk_level_name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="weight_total" label="总权重" width="90" align="right">
              <template #default="{ row }">
                {{ row.weight_total != null ? row.weight_total.toFixed(2) : '-' }}
              </template>
            </el-table-column>
          </el-table>
          <el-pagination
            class="mt-3"
            v-model:current-page="page"
            :page-size="pageSize"
            :total="total"
            small
            layout="total, prev, pager, next"
            @current-change="loadData"
          />
        </el-card>
      </el-tab-pane>

      <!-- Tab 2：诊断分析（自 quota DRG病组分析迁移） -->
      <el-tab-pane label="诊断分析" name="diagnosis">
        <el-card shadow="never" class="filter-card">
          <div class="filter-bar">
            <span class="filter-label">月份</span>
            <el-select v-model="dxMonthKey" placeholder="全部月份" clearable style="width: 140px" @change="dxPage = 1; loadDxList()">
              <el-option v-for="m in dxMonths" :key="m" :label="m" :value="m" />
            </el-select>
            <span class="filter-label">科室</span>
            <el-select v-model="dxDeptCode" placeholder="全部科室" clearable filterable style="width: 180px" @change="dxPage = 1; loadDxList()">
              <el-option v-for="d in dxDeptList" :key="d.dept_code" :label="`${d.dept_name}（${d.discharges}例）`" :value="d.dept_code" />
            </el-select>
            <el-input v-model="dxKeyword" placeholder="诊断名称模糊搜索" clearable style="width: 200px" @keyup.enter="dxPage = 1; loadDxList()" @clear="dxPage = 1; loadDxList()" />
            <el-select v-model="dxSort" style="width: 160px" @change="dxPage = 1; loadDxList()">
              <el-option label="按病案数排序" value="case_count" />
              <el-option label="按平均住院日排序" value="avg_los" />
              <el-option label="按例均费用排序" value="avg_cost" />
              <el-option label="按死亡数排序" value="death_count" />
            </el-select>
            <el-button :icon="SortUp" circle @click="toggleDxOrder" />
            <el-button type="primary" :icon="Search" @click="dxPage = 1; loadDxList()">查询</el-button>
            <el-button :icon="Download" @click="exportDxCsv">导出</el-button>
          </div>
        </el-card>

        <el-card shadow="never" class="mt-md">
          <el-table v-loading="dxLoading" :data="dxGroups" stripe border @row-click="openDxDetail" @sort-change="onDxSortChange">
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
                <el-button link type="primary" @click.stop="openDxDetail(row)">详情</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div class="pager">
            <el-pagination
              v-model:current-page="dxPage"
              v-model:page-size="dxPageSize"
              :total="dxTotal"
              :page-sizes="[15, 20, 50, 100]"
              layout="total, sizes, prev, pager, next, jumper"
              background
              @size-change="loadDxList"
              @current-change="loadDxList"
            />
          </div>
        </el-card>
      </el-tab-pane>

      <!-- Tab 3：入组推理（自 quota DRG病组分析迁移） -->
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

    <!-- 诊断分析：病组详情抽屉 -->
    <el-drawer v-model="drawerVisible" :title="dxDetail ? dxDetail.dx_name : ''" size="560px">
      <div v-if="dxDetail" v-loading="dxDetailLoading">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="编码">{{ dxDetail.dx_code }}</el-descriptions-item>
          <el-descriptions-item label="病案数">{{ dxDetail.case_count }}</el-descriptions-item>
          <el-descriptions-item label="例均住院日">{{ fmt(dxDetail.avg_los) }} 天</el-descriptions-item>
          <el-descriptions-item label="例均费用">{{ fmt(dxDetail.avg_cost) }} 元</el-descriptions-item>
          <el-descriptions-item label="死亡数">
            <span :class="{ 'text-danger': dxDetail.death_count > 0 }">{{ dxDetail.death_count }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="手术数">{{ dxDetail.surgery_count }}</el-descriptions-item>
        </el-descriptions>
        <div class="mt-md">
          <div class="section-header">月度趋势（病案数 / 例均费用）</div>
          <div ref="detailTrendRef" class="chart"></div>
        </div>
        <el-row :gutter="12" class="mt-md">
          <el-col :span="12">
            <div class="section-header">科室分布</div>
            <div ref="detailDeptRef" class="chart"></div>
          </el-col>
          <el-col :span="12">
            <div class="section-header">费用构成</div>
            <div ref="detailCostRef" class="chart"></div>
          </el-col>
        </el-row>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, nextTick, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import { Download, Search, SortUp } from '@element-plus/icons-vue'
import {
  getGroupAnalyses,
  type GroupAnalysisItem,
} from '@/api/groupAnalysis'
import { listDepartmentsFlat, type Department } from '@/api/department'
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

const router = useRouter()
const activeTab = ref('groups')

// =====================================================
// Tab 1：病组分析（原有逻辑）
// =====================================================
const loading = ref(false)
const chartLoading = ref(false)
const tableData = ref<GroupAnalysisItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)

const filters = reactive({
  dept_id: undefined as number | undefined,
  period: '' as string | undefined,
})

const deptList = ref<Department[]>([])

let barChart: echarts.ECharts | null = null
let pieChart: echarts.ECharts | null = null
const barChartRef = ref<HTMLElement>()
const pieChartRef = ref<HTMLElement>()

function riskTag(level: number): string {
  return level === 3 ? 'danger' : level === 2 ? 'warning' : 'success'
}

async function loadData() {
  loading.value = true
  try {
    const res: any = await getGroupAnalyses({
      page: page.value,
      page_size: pageSize.value,
      dept_id: filters.dept_id,
      period: filters.period,
    })
    tableData.value = res?.items || []
    total.value = res?.total || 0
    renderCharts(tableData.value)
  } finally {
    loading.value = false
  }
}

function resetQuery() {
  filters.dept_id = undefined
  filters.period = ''
  page.value = 1
  loadData()
}

function goDetail(drgCode: string) {
  router.push({ name: 'DrgGroupAnalysisDetail', params: { drgCode } })
}

function renderCharts(data: GroupAnalysisItem[]) {
  if (!barChartRef.value || !pieChartRef.value) return
  chartLoading.value = true

  // Top10 柱状图：平均费用对比
  const top10 = [...data].sort((a, b) => (b.avg_cost ?? 0) - (a.avg_cost ?? 0)).slice(0, 10)
  const barX = top10.map((r) => r.drg_code)
  const barY = top10.map((r) => r.avg_cost ?? 0)

  if (!barChart) {
    barChart = echarts.init(barChartRef.value)
  }
  barChart.setOption({
    tooltip: { trigger: 'axis', formatter: '{b}: {c} 元' },
    grid: { left: 70, right: 20, top: 20, bottom: 50 },
    xAxis: { type: 'category', data: barX, axisLabel: { rotate: 30, fontSize: 11 } },
    yAxis: { type: 'value', name: '费用(元)' },
    series: [{
      name: '平均费用',
      type: 'bar',
      data: barY,
      itemStyle: { color: '#1A73E8', borderRadius: [4, 4, 0, 0] },
      barMaxWidth: 40,
    }],
  }, true)

  // 饼图：风险分布
  const riskCount: Record<string, number> = { 低风险: 0, 中风险: 0, 高风险: 0 }
  data.forEach((r) => { riskCount[r.risk_level_name] = (riskCount[r.risk_level_name] ?? 0) + 1 })
  const pieData = [
    { value: riskCount['高风险'] ?? 0, name: '高风险', itemStyle: { color: '#FF4D4F' } },
    { value: riskCount['中风险'] ?? 0, name: '中风险', itemStyle: { color: '#FAAD14' } },
    { value: riskCount['低风险'] ?? 0, name: '低风险', itemStyle: { color: '#00A870' } },
  ].filter((d) => d.value > 0)

  if (!pieChart) {
    pieChart = echarts.init(pieChartRef.value)
  }
  pieChart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0 },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      label: { show: false },
      data: pieData.length ? pieData : [{ value: 1, name: '暂无数据', itemStyle: { color: '#ddd' } }],
    }],
  }, true)

  chartLoading.value = false
}

// =====================================================
// Tab 2：诊断分析（自 quota 迁移）
// =====================================================
const dxMonths = ref<string[]>([])
const dxDeptList = ref<Array<{ dept_code: string; dept_name: string; discharges: number }>>([])
const dxMonthKey = ref('')
const dxDeptCode = ref('')
const dxKeyword = ref('')
const dxSort = ref('case_count')
const dxOrder = ref<'asc' | 'desc'>('desc')
const dxPage = ref(1)
const dxPageSize = ref(15)
const dxTotal = ref(0)

const dxLoading = ref(false)
const dxGroups = ref<DiseaseGroupItem[]>([])

function fmt(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: digits })
}

function toggleDxOrder() {
  dxOrder.value = dxOrder.value === 'desc' ? 'asc' : 'desc'
  loadDxList()
}

function onDxSortChange({ prop, order: o }: { prop: string; order: string | null }) {
  if (!prop || !o) return
  dxSort.value = prop
  dxOrder.value = o === 'ascending' ? 'asc' : 'desc'
  loadDxList()
}

async function loadDxList() {
  dxLoading.value = true
  try {
    const data = await getDiseaseGroups({
      month_key: dxMonthKey.value || undefined,
      dept_code: dxDeptCode.value || undefined,
      keyword: dxKeyword.value || undefined,
      page: dxPage.value,
      page_size: dxPageSize.value,
      sort: dxSort.value,
      order: dxOrder.value,
    })
    dxGroups.value = data.items
    dxTotal.value = data.total
  } catch {
    /* 拦截器已提示 */
  } finally {
    dxLoading.value = false
  }
}

function exportDxCsv() {
  exportToCsv(
    `诊断分析_${dxMonthKey.value || '全年'}_${new Date().toISOString().slice(0, 10)}`,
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
    dxGroups.value as unknown as Array<Record<string, unknown>>,
  )
}

// ---------- 诊断分析详情抽屉 ----------
const drawerVisible = ref(false)
const dxDetailLoading = ref(false)
const dxDetail = ref<DiseaseGroupDetail | null>(null)
const detailTrendRef = ref<HTMLDivElement>()
const detailDeptRef = ref<HTMLDivElement>()
const detailCostRef = ref<HTMLDivElement>()
let trendChart: echarts.ECharts | null = null
let deptChart: echarts.ECharts | null = null
let costChart: echarts.ECharts | null = null

async function openDxDetail(row: DiseaseGroupItem) {
  drawerVisible.value = true
  dxDetailLoading.value = true
  try {
    dxDetail.value = await getDiseaseGroupDetail(row.dx_code)
    // 等待 v-if="dxDetail" 的 DOM 挂载后再初始化图表，否则 ref 为空导致图表不渲染
    await nextTick()
    renderDxDetailCharts()
  } catch {
    /* 拦截器已提示 */
  } finally {
    dxDetailLoading.value = false
  }
}

async function renderDxDetailCharts() {
  const d = dxDetail.value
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

// =====================================================
// Tab 3：入组推理（自 quota 迁移）
// =====================================================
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

// =====================================================
// 初始化
// =====================================================
async function loadDxFilters() {
  const filters = await getAnalyticsFilters()
  dxMonths.value = filters.months
  dxDeptList.value = filters.departments
}

function onResize() {
  barChart?.resize()
  pieChart?.resize()
  trendChart?.resize()
  deptChart?.resize()
  costChart?.resize()
}

onMounted(async () => {
  try {
    const [deptRes] = await Promise.all([listDepartmentsFlat()])
    deptList.value = deptRes || []
  } catch {
    deptList.value = []
  }
  loadData()

  try {
    await loadDxFilters()
    await loadDxList()
  } catch {
    /* 拦截器已提示 */
  }
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  barChart?.dispose()
  pieChart?.dispose()
  trendChart?.dispose()
  deptChart?.dispose()
  costChart?.dispose()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filter-form {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.text-secondary {
  color: var(--text-secondary);
  font-size: 12px;
}
.num-bold {
  font-weight: 700;
  color: #1A73E8;
}
.mt-md {
  margin-top: 14px;
}
.mt-sm {
  margin-top: 10px;
}
.filter-card .filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.filter-label {
  color: #606266;
  font-size: 13px;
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
.section-header {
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
