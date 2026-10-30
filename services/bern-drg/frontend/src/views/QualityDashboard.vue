<template>
  <div class="quality-dashboard">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>质量分析看板</span>
          <div class="header-actions">
            <el-select v-model="timeRange" size="small" style="width: 120px" @change="loadTrend">
              <el-option label="本月" value="month" />
              <el-option label="本季" value="quarter" />
              <el-option label="本年" value="year" />
              <el-option label="自定义" value="custom" />
            </el-select>
            <el-date-picker
              v-if="timeRange === 'custom'"
              v-model="customRange"
              type="daterange"
              range-separator="至"
              start-placeholder="开始"
              end-placeholder="结束"
              size="small"
              style="width: 240px"
              @change="loadData"
            />
            <el-select v-model="filterDept" size="small" placeholder="全部科室" clearable style="width: 160px" @change="loadData">
              <el-option v-for="d in deptList" :key="d.id" :label="d.dept_name" :value="d.id" />
            </el-select>
          </div>
        </div>
      </template>

      <!-- 指标概览卡片 -->
      <el-row :gutter="12" class="mt-2">
        <el-col :span="6" v-for="ind in indicators" :key="ind.indicator_code">
          <el-card shadow="hover" class="indicator-card" @click="selectIndicator(ind.indicator_code)">
            <div class="indicator-top">
              <span class="indicator-name">{{ ind.indicator_name }}</span>
              <el-tag size="small" :type="categoryColor(ind.category)">{{ ind.category_name }}</el-tag>
            </div>
            <div class="indicator-desc">{{ ind.formula }}</div>
            <div class="indicator-target" v-if="ind.target_value">
              目标值: {{ ind.target_value }}{{ ind.unit }}
            </div>
          </el-card>
        </el-col>
      </el-row>
    </el-card>

    <el-row :gutter="16" class="mt-md">
      <!-- 趋势折线图 -->
      <el-col :span="16">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>趋势分析</span>
              <el-select v-model="selectedIndicator" size="small" style="width: 200px" @change="loadTrend">
                <el-option
                  v-for="ind in indicators.filter(i => i.is_active)"
                  :key="ind.indicator_code"
                  :label="ind.indicator_name"
                  :value="ind.indicator_code"
                />
              </el-select>
            </div>
          </template>
          <div ref="trendChartRef" style="height: 320px" v-loading="loadingTrend"></div>
        </el-card>
      </el-col>

      <!-- 科室质量排名 -->
      <el-col :span="8">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>科室质量排名</span>
            </div>
          </template>
          <el-table :data="deptRanking" stripe size="small" v-loading="loadingDept">
            <el-table-column prop="dept_name" label="科室" min-width="100" />
            <el-table-column prop="value" label="指标值" width="80" align="right">
              <template #default="{ row }">
                <span :class="row.status === 'normal' ? 'text-normal' : 'text-warning'">
                  {{ row.value ?? '-' }}{{ row.unit }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="70" align="center">
              <template #default="{ row }">
                <el-tag :type="row.status === 'normal' ? 'success' : 'warning'" size="small">
                  {{ row.status === 'normal' ? '正常' : '预警' }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
          <el-pagination
            class="mt-3"
            v-model:current-page="deptPage"
            :page-size="8"
            :total="deptTotal"
            small
            layout="prev, pager, next"
            @current-change="loadDeptSummary"
          />
        </el-card>
      </el-col>
    </el-row>

    <!-- 指标数据明细表 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>指标数据明细</span>
          <el-button type="primary" size="small" :icon="Plus" @click="showDataDialog = true">录入数据</el-button>
        </div>
      </template>
      <el-table :data="qualityData" stripe v-loading="loadingData" size="small">
        <el-table-column prop="indicator_name" label="指标名称" width="160" />
        <el-table-column prop="category_name" label="类别" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="categoryTagType(row.category)">{{ row.category_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="dept_name" label="科室" width="100" />
        <el-table-column prop="period_start" label="周期" width="110">
          <template #default="{ row }">
            {{ row.period_start }} ~ {{ row.period_end }}
          </template>
        </el-table-column>
        <el-table-column prop="value" label="指标值" width="100" align="right">
          <template #default="{ row }">
            {{ row.value }}{{ row.unit }}
          </template>
        </el-table-column>
        <el-table-column label="目标/阈值" width="140">
          <template #default="{ row }">
            <span class="text-secondary">目标 {{ row.target_value ?? '-' }}{{ row.unit }}</span>
            <span v-if="row.threshold_low !== null || row.threshold_high !== null" class="text-secondary ml-1">
              {{ row.threshold_low ?? '-' }}~{{ row.threshold_high ?? '-' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="source_note" label="来源说明" min-width="160" show-overflow-tooltip />
      </el-table>
      <el-pagination
        class="mt-3"
        v-model:current-page="dataPage"
        :page-size="10"
        :total="dataTotal"
        small
        layout="total, prev, pager, next"
        @current-change="loadData"
      />
    </el-card>

    <!-- 录入数据对话框 -->
    <el-dialog v-model="showDataDialog" title="录入指标数据" width="480px">
      <el-form :model="dataForm" label-width="100px" ref="dataFormRef" :rules="dataRules">
        <el-form-item label="指标" prop="indicator_code">
          <el-select v-model="dataForm.indicator_code" placeholder="选择指标" style="width: 100%">
            <el-option
              v-for="ind in indicators.filter(i => i.is_active)"
              :key="ind.indicator_code"
              :label="ind.indicator_name"
              :value="ind.indicator_code"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="科室">
          <el-select v-model="dataForm.dept_id" placeholder="全院" clearable style="width: 100%">
            <el-option v-for="d in deptList" :key="d.id" :label="d.dept_name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="周期开始" prop="period_start">
          <el-date-picker v-model="dataForm.period_start" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="周期结束" prop="period_end">
          <el-date-picker v-model="dataForm.period_end" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="指标值" prop="value">
          <el-input-number v-model="dataForm.value" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="来源说明">
          <el-input v-model="dataForm.source_note" type="textarea" :rows="2" placeholder="数据来源说明" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDataDialog = false">取消</el-button>
        <el-button type="primary" @click="submitData" :loading="submitting">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import {
  listQualityIndicators,
  listQualityData,
  createQualityData,
  getQualityTrends,
  getQualityDeptSummary,
  type QualityIndicator,
  type QualityDataItem,
  type QualityDeptItem,
  type QualityTrendResult,
} from '@/api/quality'
import { listDepartmentsFlat, type Department } from '@/api/department'

const indicators = ref<QualityIndicator[]>([])
const deptList = ref<Department[]>([])
const selectedIndicator = ref<string>('')
const deptRanking = ref<QualityDeptItem[]>([])
const qualityData = ref<QualityDataItem[]>([])
const loadingTrend = ref(false)
const loadingDept = ref(false)
const loadingData = ref(false)
const dataTotal = ref(0)
const deptPage = ref(1)
const dataPage = ref(1)
const timeRange = ref('month')
const customRange = ref<[string, string] | null>(null)
const filterDept = ref<number | null>(null)

// 录入数据
const showDataDialog = ref(false)
const submitting = ref(false)
const dataFormRef = ref<any>(null)
const dataForm = reactive({
  indicator_code: '',
  dept_id: null as number | null,
  period_start: '',
  period_end: '',
  value: 0,
  source_note: '',
})
const dataRules = {
  indicator_code: [{ required: true, message: '请选择指标', trigger: 'change' }],
  period_start: [{ required: true, message: '请选择周期开始', trigger: 'change' }],
  period_end: [{ required: true, message: '请选择周期结束', trigger: 'change' }],
  value: [{ required: true, message: '请输入指标值', trigger: 'blur' }],
}

let trendChart: echarts.ECharts | null = null

function clearTrendChart() {
  trendChart?.clear()
}

const trendChartRef = ref<HTMLElement>()

function categoryColor(category: string) {
  const map: Record<string, string> = {
    supervision: 'success', incident: 'danger', credential: 'warning',
    surgery: 'info', consultation: '',
  }
  return map[category] || ''
}

function categoryTagType(category: string) {
  const map: Record<string, string> = {
    supervision: '', incident: 'danger', credential: 'warning',
    surgery: 'info', consultation: '',
  }
  return map[category] || 'info'
}

function selectIndicator(code: string) {
  selectedIndicator.value = code
  loadTrend()
  loadDeptSummary()
}

async function loadData() {
  loadingData.value = true
  try {
    const params: Parameters<typeof listQualityData>[0] = {}
    if (selectedIndicator.value) params.indicator_code = selectedIndicator.value
    if (filterDept.value) params.dept_id = filterDept.value
    const res = await listQualityData(params)
    qualityData.value = res || []
    dataTotal.value = qualityData.value.length
  } catch {
    qualityData.value = []
    dataTotal.value = 0
  } finally {
    loadingData.value = false
  }
}

async function loadTrend() {
  if (!selectedIndicator.value) return
  loadingTrend.value = true
  try {
    const monthsMap: Record<string, number> = { month: 6, quarter: 3, year: 12 }
    const months = monthsMap[timeRange.value] || 6
    const res = await getQualityTrends({
      indicator_code: selectedIndicator.value,
      months,
      ...(filterDept.value ? { dept_id: filterDept.value } : {}),
    })
    if (res && res.points?.length) {
      renderTrendChart(res)
    } else {
      clearTrendChart()
    }
  } catch {
    clearTrendChart()
  } finally {
    loadingTrend.value = false
  }
}

function renderTrendChart(data: QualityTrendResult) {
  if (!trendChartRef.value) return
  if (!trendChart) {
    trendChart = echarts.init(trendChartRef.value)
  }
  if (!data || !data.points?.length) {
    trendChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: 60, right: 20, top: 20, bottom: 40 },
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value', name: data?.unit || '' },
      series: [],
    })
    return
  }
  const months = data.points.map((p) => p.month)
  const values = data.points.map((p) => p.avg_value)
  const thresholds: Array<{ line: number | null; label: string }> = []
  if (data.threshold_low !== null) thresholds.push({ line: data.threshold_low, label: '下限' })
  if (data.threshold_high !== null) thresholds.push({ line: data.threshold_high, label: '上限' })
  if (data.target_value !== null) thresholds.push({ line: data.target_value, label: '目标' })

  const series = [
    {
      name: '平均值',
      type: 'line',
      data: values,
      smooth: true,
      symbol: 'circle',
      symbolSize: 8,
      lineStyle: { width: 3 },
      itemStyle: { color: '#1A73E8' },
      areaStyle: { color: 'rgba(26, 115, 232, 0.1)' },
    },
    ...thresholds.map((t, i) => ({
      name: t.label,
      type: 'line',
      data: months.map(() => t.line),
      lineStyle: { width: 2, type: 'dashed' },
      itemStyle: { color: ['#FF4D4F', '#FAAD14', '#00A870'][i] },
      symbol: 'none',
    })),
  ]

  trendChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['平均值', ...thresholds.map(t => t.label)], bottom: 0 },
    grid: { left: 60, right: 20, top: 20, bottom: 50 },
    xAxis: { type: 'category', data: months, axisLabel: { rotate: 30 } },
    yAxis: { type: 'value', name: data.unit || '' },
    series,
  }, true)
}

async function loadDeptSummary() {
  loadingDept.value = true
  try {
    const params: Parameters<typeof getQualityDeptSummary>[0] = {}
    if (selectedIndicator.value) params.indicator_code = selectedIndicator.value
    if (filterDept.value) params.dept_id = filterDept.value
    const res = await getQualityDeptSummary(params)
    deptRanking.value = res?.items || []
    deptTotal.value = deptRanking.value.length
  } catch {
    deptRanking.value = []
    deptTotal.value = 0
  } finally {
    loadingDept.value = false
  }
}

const deptTotal = ref(0)

async function submitData() {
  if (!dataFormRef.value) return
  await dataFormRef.value.validate(async (valid: boolean) => {
    if (!valid) return
    submitting.value = true
    try {
      await createQualityData({
        ...dataForm,
        dept_id: dataForm.dept_id,
      })
      ElMessage.success('数据录入成功')
      showDataDialog.value = false
      loadData()
      loadDeptSummary()
    } finally {
      submitting.value = false
    }
  })
}

onMounted(async () => {
  try {
    const [indRes, deptRes] = await Promise.all([
      listQualityIndicators({ is_active: 1 }),
      listDepartmentsFlat(),
    ])
    // 拦截器已解包：listQualityIndicators 返回指标数组本身
    indicators.value = indRes || []
    deptList.value = deptRes || []
    if (!deptList.value.length) {
      deptList.value = []
    }
    if (indicators.value.length > 0) {
      selectedIndicator.value = indicators.value[0].indicator_code
      await Promise.all([loadData(), loadTrend(), loadDeptSummary()])
    }
  } catch {
    indicators.value = []
    deptList.value = []
    deptRanking.value = []
    qualityData.value = []
    dataTotal.value = 0
    deptTotal.value = 0
  }
})

onUnmounted(() => {
  trendChart?.dispose()
  trendChart = null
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
.indicator-card {
  cursor: pointer;
  transition: transform 0.15s, box-shadow 0.15s;
}
.indicator-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.12);
}
.indicator-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.indicator-name {
  font-weight: 600;
  font-size: 14px;
  color: var(--text-primary);
}
.indicator-desc {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 6px;
}
.indicator-target {
  font-size: 12px;
  color: var(--text-secondary);
}
.text-normal { color: #00A870; font-weight: 600; }
.text-warning { color: #FF4D4F; font-weight: 600; }
.text-secondary { color: var(--text-secondary); font-size: 12px; }
.ml-1 { margin-left: 4px; }
</style>
