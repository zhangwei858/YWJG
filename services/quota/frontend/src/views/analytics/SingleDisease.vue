<template>
  <div class="single-disease-page">
    <!-- 筛选区：系统分类 + 关键词 + 仅显示有病例 + 排序 -->
    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <span class="filter-label">系统分类</span>
        <el-select v-model="systemName" placeholder="全部系统" clearable filterable style="width: 160px" @change="page=1; loadList()">
          <el-option v-for="s in systemOptions" :key="s.value" :label="s.label" :value="s.value" />
        </el-select>
        <el-input v-model="keyword" placeholder="关键词搜索（诊断名称）" clearable style="width: 200px" @keyup.enter="page=1; loadList()" @clear="page=1; loadList()" />
        <el-switch v-model="onlyWithCases" active-text="仅显示有病例" @change="page=1; loadList()" />
        <el-select v-model="sort" style="width: 140px" @change="sort=$event; page=1; loadList()">
          <el-option label="按病例数" value="case_count" />
          <el-option label="按平均住院日" value="avg_los" />
          <el-option label="按例均费用" value="avg_cost" />
          <el-option label="按死亡率" value="death_rate" />
        </el-select>
        <el-button :icon="SortUp" circle @click="toggleOrder" />
        <el-button type="primary" :icon="Search" @click="loadList">查询</el-button>
        <el-button :icon="Download" @click="exportCsv">导出</el-button>
      </div>
    </el-card>

    <!-- 单病种表格 -->
    <el-card shadow="never" class="mt-md">
      <el-table v-loading="loading" :data="items" stripe border>
        <el-table-column type="index" label="序号" width="60" />
        <el-table-column prop="disease_code" label="病种编码" width="100" />
        <el-table-column prop="disease_name" label="病种名称" min-width="160" />
        <el-table-column prop="system_name" label="系统分类" width="100" />
        <el-table-column prop="case_count" label="病例数" width="90" align="right" sortable="custom" />
        <el-table-column prop="avg_los" label="平均住院日" width="110" align="right">
          <template #default="{ row }">{{ fmt(row.avg_los) }}</template>
        </el-table-column>
        <el-table-column prop="avg_cost" label="例均费用" width="110" align="right">
          <template #default="{ row }">{{ fmt(row.avg_cost) }}</template>
        </el-table-column>
        <el-table-column prop="death_count" label="死亡数" width="80" align="right">
          <template #default="{ row }">
            <span :class="{ 'text-danger': row.death_count > 0 }">{{ row.death_count }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="death_rate" label="死亡率" width="80" align="right">
          <template #default="{ row }">{{ fmt(row.death_rate) }}%</template>
        </el-table-column>
        <el-table-column label="质量达标率" width="140">
          <template #default="{ row }">
            <el-progress
              :percentage="row.pass_rate"
              :color="progressColor(row.pass_rate)"
              :stroke-width="12"
              :show-text="false"
            />
            <span class="pass-rate-text">{{ fmt(row.pass_rate) }}%</span>
          </template>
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

    <!-- 详情抽屉 -->
    <el-drawer v-model="drawerVisible" :title="detail ? `${detail.disease_name}（${detail.disease_code}）` : ''" size="600px">
      <div v-if="detail" v-loading="detailLoading">
        <el-descriptions :column="2" border size="small" class="mt-sm">
          <el-descriptions-item label="编码">{{ detail.disease_code }}</el-descriptions-item>
          <el-descriptions-item label="系统分类">{{ detail.system_name }}</el-descriptions-item>
          <el-descriptions-item label="匹配关键词" :span="2">{{ detail.keywords }}</el-descriptions-item>
        </el-descriptions>

        <div class="section-title mt-md">月度趋势</div>
        <div ref="monthlyRef" class="chart"></div>
        <el-empty v-if="detail.monthly.length === 0" description="暂无月度数据" :image-size="60" />

        <div class="section-title mt-md">科室分布（Top 10）</div>
        <el-table :data="detail.dept_distribution.slice(0, 10)" stripe border size="small">
          <el-table-column prop="dept_name" label="科室" min-width="140" />
          <el-table-column prop="case_count" label="病例数" width="100" align="right" />
        </el-table>
        <el-empty v-if="detail.dept_distribution.length === 0" description="暂无科室数据" :image-size="60" />

        <div class="section-title mt-md">最近病例 Top 20</div>
        <el-table :data="detail.top_cases" stripe border size="small">
          <el-table-column prop="patient_no" label="病案号" width="100" />
          <el-table-column prop="dept_name" label="科室" width="120" />
          <el-table-column prop="los_days" label="住院天数" width="90" align="right">
            <template #default="{ row }">{{ row.los_days ?? '-' }}</template>
          </el-table-column>
          <el-table-column prop="total_cost" label="总费用" width="100" align="right">
            <template #default="{ row }">{{ row.total_cost ? row.total_cost.toLocaleString() : '-' }}</template>
          </el-table-column>
          <el-table-column label="死亡" width="70" align="center">
            <template #default="{ row }">
              <el-tag v-if="row.is_death" type="danger" size="small">是</el-tag>
              <el-tag v-else type="success" size="small">否</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="discharge_date" label="出院日期" width="110">
            <template #default="{ row }">{{ row.discharge_date ?? '-' }}</template>
          </el-table-column>
        </el-table>
        <el-empty v-if="detail.top_cases.length === 0" description="暂无病例数据" :image-size="60" />
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { Search, SortUp, Download } from '@element-plus/icons-vue'
import {
  getSingleDiseases,
  getSingleDiseaseDetail,
  type SingleDiseaseItem,
  type SingleDiseaseDetail,
} from '@/api/medicalAnalytics'
import { exportToCsv } from '@/utils/export'

// 系统分类选项（固定列表，与 single_disease_catalog 保持一致）
const systemOptions = [
  { label: '心血管系统', value: '心血管' },
  { label: '神经系统', value: '神经' },
  { label: '呼吸系统', value: '呼吸' },
  { label: '消化系统', value: '消化' },
  { label: '肾脏/泌尿系统', value: '肾脏' },
  { label: '骨科', value: '骨科' },
  { label: '妇产科', value: '妇产科' },
  { label: '内分泌系统', value: '内分泌' },
  { label: '肿瘤', value: '肿瘤' },
  { label: '眼科', value: '眼科' },
  { label: '儿科', value: '儿科' },
  { label: '重症', value: '重症' },
  { label: '其他', value: '其他' },
]

// ---------- 筛选 ----------
const systemName = ref('')
const keyword = ref('')
const onlyWithCases = ref(false)
const sort = ref('case_count')
const order = ref<'asc' | 'desc'>('desc')
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const loading = ref(false)
const items = ref<SingleDiseaseItem[]>([])

function fmt(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: digits })
}

function progressColor(rate: number): string {
  if (rate >= 95) return '#67C23A'
  if (rate >= 80) return '#E6A23C'
  return '#F56C6C'
}

function toggleOrder() {
  order.value = order.value === 'desc' ? 'asc' : 'desc'
  loadList()
}

async function loadList() {
  loading.value = true
  try {
    const data = await getSingleDiseases({
      system_name: systemName.value || undefined,
      keyword: keyword.value || undefined,
      page: page.value,
      page_size: pageSize.value,
      sort: sort.value,
      order: order.value,
      only_with_cases: onlyWithCases.value,
    })
    items.value = data.items
    total.value = data.total
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

function exportCsv() {
  exportToCsv(
    `单病种质量_${new Date().toISOString().slice(0, 10)}`,
    [
      { key: 'disease_code', label: '病种编码' },
      { key: 'disease_name', label: '病种名称' },
      { key: 'system_name', label: '系统分类' },
      { key: 'case_count', label: '病例数' },
      { key: 'avg_los', label: '平均住院日' },
      { key: 'avg_cost', label: '例均费用' },
      { key: 'death_count', label: '死亡数' },
      { key: 'death_rate', label: '死亡率%' },
      { key: 'pass_rate', label: '质量达标率%' },
    ],
    items.value as unknown as Array<Record<string, unknown>>,
  )
}

// ---------- 详情抽屉 ----------
const drawerVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<SingleDiseaseDetail | null>(null)
const monthlyRef = ref<HTMLDivElement>()
let monthlyChart: echarts.ECharts | null = null

async function openDetail(row: SingleDiseaseItem) {
  drawerVisible.value = true
  detailLoading.value = true
  try {
    detail.value = await getSingleDiseaseDetail(row.disease_code)
    await nextTick()
    renderMonthlyChart()
  } catch {
    /* 拦截器已提示 */
  } finally {
    detailLoading.value = false
  }
}

function renderMonthlyChart() {
  const el = monthlyRef.value
  if (!el || !detail.value) return
  if (monthlyChart) monthlyChart.dispose()
  monthlyChart = echarts.init(el)
  const months = detail.value.monthly.map((m) => m.month)
  if (!months.length) {
    monthlyChart.clear()
    return
  }
  monthlyChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['病例数', '例均费用'], bottom: 0 },
    grid: { left: 48, right: 60, top: 24, bottom: 40 },
    xAxis: { type: 'category', data: months, axisLabel: { rotate: 30 } },
    yAxis: [
      { type: 'value', name: '病例数' },
      { type: 'value', name: '费用(元)', axisLabel: { formatter: (v: number) => (v >= 10000 ? `${(v / 10000).toFixed(1)}万` : `${v}`) } },
    ],
    series: [
      { name: '病例数', type: 'bar', data: detail.value!.monthly.map((m) => m.case_count), itemStyle: { color: '#409EFF' }, barMaxWidth: 28 },
      { name: '例均费用', type: 'line', yAxisIndex: 1, data: detail.value!.monthly.map((m) => m.avg_cost), smooth: true, itemStyle: { color: '#F56C6C' } },
    ],
  })
}

// ---------- 初始化 ----------
async function loadFilters() {
  // 单病种页面不需要外部筛选字典
}

function onResize() {
  monthlyChart?.resize()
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
  monthlyChart?.dispose()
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
  margin-top: 8px;
}
.pager {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}
.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}
.chart {
  width: 100%;
  height: 260px;
}
.pass-rate-text {
  font-size: 12px;
  color: #909399;
  margin-left: 6px;
  vertical-align: middle;
}
.text-danger {
  color: #f56c6c;
  font-weight: 600;
}
:deep(.el-progress-bar__outer) {
  margin-right: 8px;
}
</style>
