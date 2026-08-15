<template>
  <div class="surgery-level-query">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>手术级别查询</span>
          <div class="header-actions">
            <el-input
              v-model="searchQuery"
              placeholder="搜索医师姓名/手术名称"
              clearable
              style="width: 220px"
              @keyup.enter="loadData"
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <el-select v-model="filterLevel" placeholder="手术级别" clearable size="small" style="width: 130px" @change="loadData">
              <el-option label="一级手术" value="1" />
              <el-option label="二级手术" value="2" />
              <el-option label="三级手术" value="3" />
              <el-option label="四级手术" value="4" />
            </el-select>
            <el-select v-model="filterDept" placeholder="科室" clearable size="small" style="width: 130px" @change="loadData">
              <el-option v-for="d in deptList" :key="d.id" :label="d.dept_name" :value="d.dept_code" />
            </el-select>
            <el-button type="primary" size="small" @click="loadData">查询</el-button>
            <el-button size="small" @click="resetQuery">重置</el-button>
          </div>
        </div>
      </template>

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
          <template #header>
            <div class="card-header">
              <span>手术级别分布</span>
            </div>
          </template>
          <div ref="pieChartRef" style="height: 280px"></div>
        </el-card>
      </el-col>

      <!-- 各科室手术量柱状图 -->
      <el-col :span="14">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>各科室手术量</span>
            </div>
          </template>
          <div ref="barChartRef" style="height: 280px"></div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>手术明细列表</span>
          <el-button type="primary" size="small" :icon="Download">导出</el-button>
        </div>
      </template>
      <el-table :data="tableData" stripe v-loading="loading" size="small" style="width: 100%">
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
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getSurgeryLevelRecords, type SurgeryRecord } from '@/api/surgery'
import { listDepartmentsTree } from '@/api/department'

const searchQuery = ref('')
const filterLevel = ref<string | null>(null)
const filterDept = ref<string | null>(null)
const loading = ref(false)
const page = ref(1)
const pageSize = ref(10)
const total = ref(0)

const deptList = ref<{ id: number; dept_code: string; dept_name: string }[]>([])

const tableData = ref<SurgeryRecord[]>([])
let pieChart: echarts.ECharts | null = null
let barChart: echarts.ECharts | null = null

const pieChartRef = ref<HTMLElement>()
const barChartRef = ref<HTMLElement>()

const levelStats = computed(() => {
  const items = tableData.value
  return [1, 2, 3, 4].map((level) => ({
    level,
    label: `${level}级手术`,
    value: items.filter((r: SurgeryRecord) => r.surgery_level === String(level)).length,
  }))
})

function resetQuery() {
  searchQuery.value = ''
  filterLevel.value = null
  filterDept.value = null
  page.value = 1
  loadData()
}

async function loadData() {
  loading.value = true
  try {
    const params: any = { page: page.value, page_size: pageSize.value }
    if (searchQuery.value) params.keyword = searchQuery.value
    if (filterLevel.value) params.surgery_level = parseInt(filterLevel.value)
    if (filterDept.value) params.dept_code = filterDept.value
    const res: any = await getSurgeryLevelRecords(params)
    tableData.value = res.items || []
    total.value = res.total || 0
  } catch {
    tableData.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function renderPieChart() {
  if (!pieChartRef.value) return
  if (!pieChart) {
    pieChart = echarts.init(pieChartRef.value)
  }
  const levelCounts = [1, 2, 3, 4].map((level) => ({
    value: levelStats.value.find(s => s.level === level)?.value || 0,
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

function renderBarChart() {
  if (!barChartRef.value) return
  if (!barChart) {
    barChart = echarts.init(barChartRef.value)
  }
  const deptMap: Record<string, number> = {}
  tableData.value.forEach((r) => {
    if (r.dept_name) deptMap[r.dept_name] = (deptMap[r.dept_name] || 0) + 1
  })
  const deptNames = Object.keys(deptMap)
  const deptData = deptNames.map((name) => ({
    value: deptMap[name],
    name,
    itemStyle: { color: '#1A73E8' },
  }))
  barChart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 60, right: 20, top: 10, bottom: 30 },
    xAxis: { type: 'category', data: deptNames, axisLabel: { rotate: 20 } },
    yAxis: { type: 'value', name: '手术量' },
    series: [{
      type: 'bar',
      data: deptData,
      barWidth: '50%',
    }],
  }, true)
}

function handleResize() {
  pieChart?.resize()
  barChart?.resize()
}

onMounted(async () => {
  try {
    const tree: any = await listDepartmentsTree()
    function flatten(nodes: any[]) {
      nodes.forEach(n => {
        deptList.value.push({ id: n.id, dept_code: n.dept_code || String(n.id), dept_name: n.dept_name })
        if (n.children) flatten(n.children)
      })
    }
    flatten(tree)
  } catch {}
  loadData()
  renderPieChart()
  renderBarChart()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  pieChart?.dispose()
  barChart?.dispose()
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.header-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}
.stat-mini-card {
  cursor: default;
  text-align: center;
  padding: 12px;
}
.stat-mini-label {
  font-size: 12px;
  color: var(--text-secondary);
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
