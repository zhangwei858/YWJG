<template>
  <div class="drg-group-analysis">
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
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import {
  getGroupAnalyses,
  type GroupAnalysisItem,
} from '@/api/groupAnalysis'
import { listDepartmentsFlat, type Department } from '@/api/department'

const router = useRouter()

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

onMounted(async () => {
  try {
    const [deptRes] = await Promise.all([listDepartmentsFlat()])
    deptList.value = deptRes || []
  } catch {
    deptList.value = []
  }
  loadData()
})

onUnmounted(() => {
  barChart?.dispose()
  pieChart?.dispose()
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
</style>
