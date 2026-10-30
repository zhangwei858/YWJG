<template>
  <div class="core-systems-page">
    <!-- KPI 卡片 -->
    <el-row :gutter="16" v-loading="statsLoading">
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-blue">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(59,130,246,0.12)">
              <el-icon :size="28" color="#3b82f6"><DocumentChecked /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#3b82f6">{{ totalSystems }}</div>
              <div class="stat-label">制度总数</div>
            </div>
          </div>
          <div class="stat-sub">核心制度配置项</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-green">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(16,185,129,0.12)">
              <el-icon :size="28" color="#10b981"><VideoPlay /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#10b981">{{ totalExecutions }}</div>
              <div class="stat-label">执行记录数</div>
            </div>
          </div>
          <div class="stat-sub">累计执行记录</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-orange">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(245,158,11,0.12)">
              <el-icon :size="28" color="#f59e0b"><DataLine /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#f59e0b">{{ avgCompletionRate }}%</div>
              <div class="stat-label">平均完成率</div>
            </div>
          </div>
          <div class="stat-sub">各制度平均</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-purple">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(139,92,246,0.12)">
              <el-icon :size="28" color="#8b5cf6"><TrendCharts /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#8b5cf6">{{ activeSystems }}</div>
              <div class="stat-label">生效中制度</div>
            </div>
          </div>
          <div class="stat-sub">is_active = true</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表 + 操作栏 -->
    <el-row :gutter="16" class="mt-4">
      <el-col :xs="24" :lg="16">
        <el-card shadow="never">
          <template #header>
            <span class="card-title">按类别平均执行率</span>
          </template>
          <div ref="chartRef" class="chart-box"></div>
        </el-card>
      </el-col>
      <el-col :xs="24" :lg="8">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span class="card-title">制度列表</span>
              <el-button type="primary" size="small" :icon="Plus" @click="openCreateExec">新增执行记录</el-button>
            </div>
          </template>
          <el-table :data="systems" v-loading="listLoading" stripe size="small" max-height="420">
            <el-table-column prop="system_name" label="制度名称" min-width="140" show-overflow-tooltip />
            <el-table-column prop="category" label="类别" width="100">
              <template #default="{ row }">
                <el-tag size="small" type="info">{{ row.category }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="check_frequency" label="检查频次" width="90" />
            <el-table-column prop="exec_count" label="执行次数" width="80" align="center" />
            <el-table-column prop="avg_completion" label="平均完成率" width="100">
              <template #default="{ row }">
                <el-progress
                  :percentage="Math.round(row.avg_completion)"
                  :color="completionColor(row.avg_completion)"
                  :stroke-width="6"
                  :show-text="false"
                />
                <span class="rate-text">{{ Math.round(row.avg_completion) }}%</span>
              </template>
            </el-table-column>
            <el-table-column prop="is_active" label="状态" width="70" align="center">
              <template #default="{ row }">
                <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
                  {{ row.is_active ? '生效' : '停用' }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>

    <!-- 新增执行记录对话框 -->
    <el-dialog v-model="execDialogVisible" title="新增执行记录" width="560px" destroy-on-close>
      <el-form ref="execFormRef" :model="execForm" :rules="execRules" label-width="110px">
        <el-form-item label="核心制度" prop="config_id">
          <el-select v-model="execForm.config_id" placeholder="请选择制度" style="width:100%">
            <el-option
              v-for="s in activeSystemsList"
              :key="s.id"
              :label="s.system_name"
              :value="s.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="执行科室" prop="dept_id">
          <el-select v-model="execForm.dept_id" placeholder="请选择科室" style="width:100%">
            <el-option
              v-for="d in deptList"
              :key="d.id"
              :label="d.dept_name"
              :value="d.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="执行日期" prop="exec_date">
          <el-date-picker
            v-model="execForm.exec_date"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            style="width:100%"
          />
        </el-form-item>
        <el-form-item label="执行医师" prop="executor_id">
          <el-select
            v-model="execForm.executor_id"
            placeholder="可选，输入姓名/工号搜索"
            clearable
            filterable
            remote
            :remote-method="searchPhysicians"
            :loading="physicianLoading"
            style="width:100%"
          >
            <el-option
              v-for="p in physicianList"
              :key="p.id"
              :label="`${p.name}（${p.physician_code}）`"
              :value="p.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="完成率" prop="completion_rate">
          <el-slider v-model="execForm.completion_rate" :min="0" :max="100" :step="5" show-input style="width:100%" />
          <span class="slider-tip">{{ execForm.completion_rate }}%</span>
        </el-form-item>
        <el-form-item label="存在问题">
          <el-input v-model="execForm.issues" type="textarea" :rows="3" placeholder="描述执行中发现的问题（可选）" maxlength="500" show-word-limit />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="execForm.remark" type="textarea" :rows="2" placeholder="其他说明（可选）" maxlength="256" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="execDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="execSubmitting" @click="submitExec">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus, DocumentChecked, VideoPlay, DataLine, TrendCharts } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import {
  getCoreSystems, getCoreSystemsStats, createCoreSystemExecution,
  type CoreSystem, type CoreSystemStats,
} from '@/api/coreSystem'
import { listDepartmentsFlat, type Department } from '@/api/department'
import { listPhysicians, type Physician } from '@/api/physician'

// =====================================================
// 数据
// =====================================================
const systems = ref<CoreSystem[]>([])
const stats = ref<CoreSystemStats[]>([])
const deptList = ref<Department[]>([])
const physicianList = ref<Physician[]>([])

const statsLoading = ref(false)
const listLoading = ref(false)
const physicianLoading = ref(false)

// 图表
const chartRef = ref<HTMLElement>()
const chart = ref<echarts.ECharts | null>(null)
const chartLoaded = ref(false)

// =====================================================
// 计算属性
// =====================================================
const totalSystems = computed(() => systems.value.length)
const activeSystems = computed(() => systems.value.filter(s => s.is_active).length)
const totalExecutions = computed(() => systems.value.reduce((s, r) => s + r.exec_count, 0))
const avgCompletionRate = computed(() => {
  if (!systems.value.length) return 0
  const sum = systems.value.reduce((s, r) => s + r.avg_completion, 0)
  return Math.round((sum / systems.value.length) * 10) / 10
})
const activeSystemsList = computed(() => systems.value.filter(s => s.is_active))

// =====================================================
// 加载数据
// =====================================================
async function loadSystems() {
  listLoading.value = true
  try {
    const res: any = await getCoreSystems()
    // 拦截器已解包：getCoreSystems 返回制度数组本身
    systems.value = res || []
    renderChart()
  } catch (e: any) {
    ElMessage.error(e.message || '加载制度列表失败')
  } finally {
    listLoading.value = false
  }
}

async function loadStats() {
  statsLoading.value = true
  try {
    const res: any = await getCoreSystemsStats()
    stats.value = res || []
  } catch (e: any) {
    // stats 为非关键数据，静默失败
  } finally {
    statsLoading.value = false
  }
}

async function loadDepartments() {
  try {
    const res: any = await listDepartmentsFlat()
    deptList.value = res || []
  } catch (e: any) {
    // 非关键
  }
}

// 初载仅拉 20 条，避免一次拉 500 条全量医师；其余走远程搜索
async function loadPhysicians() {
  try {
    const res: any = await listPhysicians({ keyword: undefined, page: 1, page_size: 20 })
    physicianList.value = res?.items || []
  } catch {
    // 非关键数据，静默失败
  }
}

// el-select remote 远程搜索：按姓名/工号模糊匹配
async function searchPhysicians(keyword: string) {
  physicianLoading.value = true
  try {
    const res: any = await listPhysicians({ keyword: keyword || undefined, page: 1, page_size: 20 })
    physicianList.value = res?.items || []
  } catch {
    // 搜索失败保留现有选项，请求类异常由拦截器提示
  } finally {
    physicianLoading.value = false
  }
}

// =====================================================
// 图表渲染
// =====================================================
function renderChart() {
  if (!chartRef.value) return
  if (!chart.value) chart.value = echarts.init(chartRef.value)

  const categoryMap: Record<string, string> = {}
  const colors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4', '#f97316']
  const categories = [...new Set(systems.value.map(s => s.category))]

  categories.forEach((cat, i) => {
    categoryMap[cat] = colors[i % colors.length]
  })

  chart.value.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: {
      type: 'category',
      data: categories,
      axisLabel: { color: '#64748b', fontSize: 12 },
      axisLine: { lineStyle: { color: '#e2e8f0' } },
    },
    yAxis: {
      type: 'value',
      name: '平均完成率(%)',
      nameTextStyle: { color: '#94a3b8', fontSize: 11 },
      max: 100,
      axisLabel: { color: '#94a3b8', formatter: '{value}%' },
      splitLine: { lineStyle: { color: '#f1f5f9' } },
    },
    series: [
      {
        name: '平均完成率',
        type: 'bar',
        barWidth: '45%',
        data: categories.map(cat => {
          const catSystems = systems.value.filter(s => s.category === cat)
          const avg = catSystems.length
            ? catSystems.reduce((s, r) => s + r.avg_completion, 0) / catSystems.length
            : 0
          return Math.round(avg * 10) / 10
        }),
        itemStyle: {
          color: (params: any) => categoryMap[params.name] || '#3b82f6',
          borderRadius: [6, 6, 0, 0],
        },
        label: { show: true, position: 'top', formatter: '{c}%', color: '#64748b', fontSize: 11 },
      },
    ],
  }, true)
  chartLoaded.value = true
}

// =====================================================
// 执行记录
// =====================================================
const execDialogVisible = ref(false)
const execFormRef = ref<any>(null)
const execSubmitting = ref(false)
const execForm = ref({
  config_id: undefined as number | undefined,
  dept_id: undefined as number | undefined,
  exec_date: new Date().toISOString().slice(0, 10),
  executor_id: undefined as number | undefined,
  completion_rate: 100,
  issues: '',
  remark: '',
})
const execRules = {
  config_id: [{ required: true, message: '请选择核心制度', trigger: 'change' }],
  dept_id: [{ required: true, message: '请选择执行科室', trigger: 'change' }],
  exec_date: [{ required: true, message: '请选择执行日期', trigger: 'change' }],
  completion_rate: [{ required: true, message: '请设置完成率', trigger: 'change' }],
}

function openCreateExec() {
  execForm.value = {
    config_id: undefined,
    dept_id: undefined,
    exec_date: new Date().toISOString().slice(0, 10),
    executor_id: undefined,
    completion_rate: 100,
    issues: '',
    remark: '',
  }
  execDialogVisible.value = true
}

async function submitExec() {
  if (!execFormRef.value) return
  await execFormRef.value.validate(async (valid: boolean) => {
    if (!valid) return
    execSubmitting.value = true
    try {
      const f = execForm.value
      if (f.config_id == null) return
      await createCoreSystemExecution({ ...f, config_id: f.config_id })
      ElMessage.success('执行记录已创建')
      execDialogVisible.value = false
      loadSystems()
      loadStats()
    } catch (e: any) {
      ElMessage.error(e.message || '创建失败')
    } finally {
      execSubmitting.value = false
    }
  })
}

// =====================================================
// 辅助函数
// =====================================================
function completionColor(rate: number): string {
  if (rate >= 90) return '#10b981'
  if (rate >= 70) return '#f59e0b'
  return '#ef4444'
}

// =====================================================
// 生命周期
// =====================================================
onMounted(() => {
  Promise.all([loadSystems(), loadStats(), loadDepartments(), loadPhysicians()])
})

watch(() => systems.value.length, () => { nextTick(() => renderChart()) })
const handleResize = () => chart.value?.resize()
window.addEventListener('resize', handleResize)
onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chart.value?.dispose(); chart.value = null
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.card-title {
  font-size: 14px;
  font-weight: 600;
  color: #1e293b;
}
.mt-4 { margin-top: 16px; }
.chart-box { width: 100%; height: 280px; }
.stat-card { border-radius: 10px; overflow: hidden; transition: transform 0.2s; }
.stat-card:hover { transform: translateY(-2px); }
.stat-card-inner { display: flex; align-items: center; gap: 14px; }
.stat-icon { width: 52px; height: 52px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-info { flex: 1; min-width: 0; }
.stat-value { font-size: 26px; font-weight: 700; line-height: 1.2; }
.stat-label { font-size: 12px; color: #94a3b8; margin-top: 2px; }
.stat-sub { font-size: 11px; color: #cbd5e1; margin-top: 8px; padding-top: 8px; border-top: 1px solid #f1f5f9; }
.rate-text { display: block; text-align: center; font-size: 11px; color: #94a3b8; margin-top: 2px; }
.slider-tip { font-size: 12px; color: #64748b; margin-top: 4px; display: block; }
</style>
