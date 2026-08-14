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
              <el-option v-for="d in deptList" :key="d.id" :label="d.dept_name" :value="d.id" />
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
        <el-table-column prop="case_no" label="病案号" width="130" />
        <el-table-column prop="surgery_name" label="手术名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="level_name" label="手术级别" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="row.level === 4 ? 'danger' : row.level === 3 ? 'warning' : row.level === 2 ? 'info' : 'success'" size="small">
              第{{ row.level }}级
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="surgeon" label="主刀医师" width="100" />
        <el-table-column prop="dept_name" label="科室" width="120" />
        <el-table-column prop="anesthesia" label="麻醉方式" width="100" />
        <el-table-column prop="surgery_date" label="手术日期" width="110" />
        <el-table-column prop="length_of_stay" label="住院天数" width="90" align="center" />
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
import { ref, onMounted, onUnmounted } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const searchQuery = ref('')
const filterLevel = ref<string | null>(null)
const filterDept = ref<string | null>(null)
const loading = ref(false)
const page = ref(1)
const pageSize = ref(10)
const total = ref(0)

const deptList = ref([
  { id: 1, dept_name: '骨科' },
  { id: 2, dept_name: '普外科' },
  { id: 3, dept_name: '心外科' },
  { id: 4, dept_name: '神经外科' },
  { id: 5, dept_name: '眼科' },
  { id: 6, dept_name: '泌尿外科' },
])

const tableData = ref<any[]>([])
let pieChart: echarts.ECharts | null = null
let barChart: echarts.ECharts | null = null

const pieChartRef = ref<HTMLElement>()
const barChartRef = ref<HTMLElement>()

function resetQuery() {
  searchQuery.value = ''
  filterLevel.value = null
  filterDept.value = null
  page.value = 1
  loadData()
}

function loadData() {
  loading.value = true
  setTimeout(() => {
    tableData.value = generateMockData()
    total.value = 1286
    loading.value = false
  }, 500)
}

function generateMockData() {
  const surgeries = [
    '腹腔镜胆囊切除术', '阑尾切除术', '膝关节置换术', '髋关节置换术',
    '冠状动脉搭桥术', '脑肿瘤切除术', '白内障超声乳化术', '前列腺切除术',
    '胃癌根治术', '肝癌切除术', '甲状腺切除术', '肺叶切除术',
  ]
  const surgeons = ['张伟', '李娜', '王芳', '刘洋', '陈静', '杨敏']
  const anesthesias = ['全麻', '局麻', '椎管内麻醉', '全麻+神经阻滞']
  const depts = ['普外科', '骨科', '心外科', '神经外科', '眼科', '泌尿外科']
  const data = []
  for (let i = 0; i < pageSize.value; i++) {
    const level = Math.floor(Math.random() * 4) + 1
    data.push({
      case_no: `2026${String(Math.floor(Math.random() * 99999)).padStart(5, '0')}`,
      surgery_name: surgeries[Math.floor(Math.random() * surgeries.length)],
      level,
      level_name: `${level}级`,
      surgeon: surgeons[Math.floor(Math.random() * surgeons.length)],
      dept_name: depts[Math.floor(Math.random() * depts.length)],
      anesthesia: anesthesias[Math.floor(Math.random() * anesthesias.length)],
      surgery_date: `2026-0${Math.floor(Math.random() * 8) + 1}/${String(Math.floor(Math.random() * 28) + 1).padStart(2, '0')}`,
      length_of_stay: Math.floor(Math.random() * 14) + 3,
    })
  }
  return data
}

function renderPieChart() {
  if (!pieChartRef.value) return
  if (!pieChart) {
    pieChart = echarts.init(pieChartRef.value)
  }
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
      data: [
        { value: 342, name: '一级手术', itemStyle: { color: '#00A870' } },
        { value: 521, name: '二级手术', itemStyle: { color: '#1A73E8' } },
        { value: 286, name: '三级手术', itemStyle: { color: '#FAAD14' } },
        { value: 137, name: '四级手术', itemStyle: { color: '#FF4D4F' } },
      ],
    }],
  }, true)
}

function renderBarChart() {
  if (!barChartRef.value) return
  if (!barChart) {
    barChart = echarts.init(barChartRef.value)
  }
  const deptNames = ['骨科', '普外科', '心外科', '神经外科', '眼科', '泌尿外科']
  const deptData = deptNames.map(() => Math.floor(Math.random() * 200) + 50)
  barChart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 60, right: 20, top: 10, bottom: 30 },
    xAxis: { type: 'category', data: deptNames, axisLabel: { rotate: 20 } },
    yAxis: { type: 'value', name: '手术量' },
    series: [{
      type: 'bar',
      data: deptData.map((v, i) => ({
        value: v,
        itemStyle: {
          color: ['#1A73E8', '#00A870', '#FAAD14', '#FF4D4F', '#722ED1', '#13C2C2'][i % 6],
        },
      })),
      barWidth: '50%',
    }],
  }, true)
}

function handleResize() {
  pieChart?.resize()
  barChart?.resize()
}

onMounted(() => {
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
