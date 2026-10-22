<template>
  <div class="satisfaction-survey">
    <!-- 问卷列表 -->
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>满意度调查</span>
          <div class="header-actions">
            <el-button type="primary" :icon="Plus" @click="openCreateDialog">新建问卷</el-button>
            <el-button :icon="Refresh" @click="loadList">刷新</el-button>
          </div>
        </div>
      </template>

      <!-- 筛选栏 -->
      <el-form :inline="true" class="filter-form">
        <el-form-item label="问卷类型">
          <el-select v-model="filter.survey_type" placeholder="全部" clearable style="width: 140px">
            <el-option label="门诊" value="outpatient" />
            <el-option label="住院" value="inpatient" />
            <el-option label="职工" value="staff" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filter.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="草稿" :value="0" />
            <el-option label="进行中" :value="1" />
            <el-option label="已结束" :value="2" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadList">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- 列表 -->
      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="survey_code" label="编号" width="170" />
        <el-table-column prop="survey_name" label="标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="survey_type_name" label="类型" width="100">
          <template #default="{ row }">
            <el-tag size="small">{{ row.survey_type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTag(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="答卷数" width="90" align="center">
          <template #default="{ row }">
            <span class="count-num">{{ row.response_count }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="start_date" label="开始日期" width="110" />
        <el-table-column prop="end_date" label="结束日期" width="110" />
        <el-table-column prop="creator_name" label="创建人" width="100" />
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewStatistics(row.id)">统计</el-button>
            <el-button size="small" link @click="viewDetail(row.id)">详情</el-button>
            <el-button
              v-if="row.status === 0"
              size="small"
              type="success"
              link
              @click="onPublish(row.id)"
            >发布</el-button>
            <el-button
              v-if="row.status !== 1"
              size="small"
              type="danger"
              link
              @click="onDelete(row.id)"
            >删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        class="mt-4"
        v-model:current-page="filter.page"
        v-model:page-size="filter.page_size"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadList"
        @current-change="loadList"
      />
    </el-card>

    <!-- 新建问卷对话框 -->
    <el-dialog
      v-model="createVisible"
      title="新建问卷"
      width="760px"
      destroy-on-close
    >
      <el-form ref="createFormRef" :model="createForm" :rules="createRules" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="16">
            <el-form-item label="问卷标题" prop="title">
              <el-input v-model="createForm.title" placeholder="请输入问卷标题" maxlength="255" show-word-limit />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="问卷类型" prop="survey_type">
              <el-select v-model="createForm.survey_type" placeholder="选择类型" style="width: 100%">
                <el-option label="门诊" value="outpatient" />
                <el-option label="住院" value="inpatient" />
                <el-option label="职工" value="staff" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="描述">
          <el-input v-model="createForm.description" type="textarea" :rows="2" placeholder="问卷描述（可选）" maxlength="512" show-word-limit />
        </el-form-item>
        <el-form-item label="时间范围">
          <el-col :span="11">
            <el-date-picker
              v-model="createForm.start_date"
              type="datetime"
              placeholder="开始时间"
              value-format="YYYY-MM-DDTHH:mm"
              style="width: 100%"
            />
          </el-col>
          <el-col :span="2" class="text-center">—</el-col>
          <el-col :span="11">
            <el-date-picker
              v-model="createForm.end_date"
              type="datetime"
              placeholder="结束时间"
              value-format="YYYY-MM-DDTHH:mm"
              style="width: 100%"
            />
          </el-col>
        </el-form-item>
        <el-form-item label="匿名提交">
          <el-switch v-model="createForm.anonymity" :active-value="1" :inactive-value="0" />
          <span class="form-tip">{{ createForm.anonymity === 1 ? '提交时不显示姓名' : '提交时显示姓名' }}</span>
        </el-form-item>

        <!-- 题目列表 -->
        <el-form-item label="题目设置">
          <div class="questions-editor">
            <div
              v-for="(q, idx) in createForm.questions"
              :key="idx"
              class="question-item"
            >
              <div class="question-header">
                <span class="question-index">Q{{ idx + 1 }}</span>
                <el-select v-model="q.question_type" size="small" style="width: 120px; margin-right: 8px">
                  <el-option label="单选" value="radio" />
                  <el-option label="评分" value="slider" />
                  <el-option label="文本" value="textarea" />
                </el-select>
                <el-checkbox v-model="q.required" size="small">必填</el-checkbox>
                <el-button size="small" type="danger" text @click="removeQuestion(idx)">删除</el-button>
              </div>
              <el-form-item :prop="`questions.${idx}.question_text`" :rules="createRules.title" class="mt-2">
                <el-input v-model="q.question_text" placeholder="请输入题目内容" />
              </el-form-item>
              <template v-if="q.question_type === 'radio'">
                <div class="options-editor">
                  <div
                    v-for="(opt, oidx) in (q.options || [])"
                    :key="oidx"
                    class="option-row"
                  >
                    <el-input v-model="q.options![oidx]" placeholder="选项内容" style="flex:1" />
                    <el-button size="small" type="danger" text @click="q.options!.splice(oidx, 1)">删除</el-button>
                  </div>
                  <el-button size="small" type="primary" text @click="q.options!.push('选项')">+ 添加选项</el-button>
                </div>
              </template>
              <template v-else-if="q.question_type === 'slider'">
                <div class="form-tip">1–5 分评分，提交值填 1~5 的整数</div>
              </template>
            </div>
            <el-button type="dashed" block :icon="Plus" @click="addQuestion">添加题目</el-button>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="onCreate">创建</el-button>
      </template>
    </el-dialog>

    <!-- 统计对话框 -->
    <el-dialog
      v-model="statVisible"
      :title="`统计 — ${statData.survey_name || ''}`"
      width="900px"
      destroy-on-close
    >
      <div v-loading="statLoading" class="stat-content">
        <el-empty v-if="!statData.statistics?.length" description="暂无答卷数据" />
        <template v-else>
          <el-alert
            type="info"
            :description="`共 ${statData.total_responses} 份有效答卷`"
            :closable="false"
            class="mb-4"
          />
          <div
            v-for="(item, idx) in statData.statistics"
            :key="idx"
            class="stat-block"
          >
            <div class="stat-block-title">{{ idx + 1 }}. {{ item.question_text }}</div>
            <div class="stat-block-body">
              <template v-if="item.question_type === 'slider'">
                <el-statistic
                  v-if="item.avg_score !== null"
                  :title="'平均分'"
                  :value="item.avg_score"
                  :precision="2"
                />
                <span v-else class="text-muted">暂无评分数据</span>
                <span class="stat-count">（{{ item.answer_count }} 人作答）</span>
              </template>
              <template v-else-if="item.question_type === 'radio'">
                <div ref="pieChartRefs[idx]" class="mini-chart"></div>
                <div class="dist-list">
                  <div v-for="(cnt, label) in item.distribution" :key="label" class="dist-row">
                    <span class="dist-label">{{ label }}</span>
                    <el-progress
                      :percentage="statData.total_responses ? Math.round(cnt / statData.total_responses * 100) : 0"
                      :show-text="false"
                      :stroke-width="8"
                      striped
                      striped-flow
                    />
                    <span class="dist-val">{{ cnt }} 人</span>
                  </div>
                </div>
                <span class="stat-count">（{{ item.answer_count }} 人作答）</span>
              </template>
              <template v-else>
                <span class="text-muted">{{ item.answer_count }} 人作答，文本类型无统计图表</span>
              </template>
            </div>
          </div>
        </template>
      </div>
      <template #footer>
        <el-button @click="statVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 详情对话框 -->
    <el-dialog
      v-model="detailVisible"
      title="问卷详情"
      width="640px"
      destroy-on-close
    >
      <el-descriptions :column="2" border v-if="detail">
        <el-descriptions-item label="编号">{{ detail.survey_code }}</el-descriptions-item>
        <el-descriptions-item label="类型">{{ (detail as any).survey_type_name || detail.survey_type }}</el-descriptions-item>
        <el-descriptions-item label="标题" :span="2">{{ detail.survey_name }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusTag(detail.status)" size="small">{{ (detail as any).status_name || '' }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="答卷数">{{ (detail as any).response_count ?? 0 }}</el-descriptions-item>
        <el-descriptions-item label="开始日期">{{ (detail as any).start_date || '不限' }}</el-descriptions-item>
        <el-descriptions-item label="结束日期">{{ (detail as any).end_date || '不限' }}</el-descriptions-item>
        <el-descriptions-item label="匿名提交">
          <el-tag :type="(detail as any).anonymity === 1 ? 'info' : 'warning'" size="small">
            {{ (detail as any).anonymity === 1 ? '匿名' : '实名' }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="创建人">{{ (detail as any).creator_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="描述" :span="2">
          {{ (detail as any).description || '无' }}
        </el-descriptions-item>
      </el-descriptions>
      <div v-if="detail" class="mt-4">
        <div class="section-title">题目列表</div>
        <el-table :data="(detail as any).question_json || []" stripe size="small">
          <el-table-column prop="question_text" label="题目" min-width="200" show-overflow-tooltip />
          <el-table-column label="类型" width="100">
            <template #default="{ row }">
              <el-tag size="small">{{ typeLabel(row.question_type) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="选项" width="200" show-overflow-tooltip>
            <template #default="{ row }">
              {{ (row.options || []).join('、') || '-' }}
            </template>
          </el-table-column>
          <el-table-column label="必填" width="80" align="center">
            <template #default="{ row }">
              <el-tag :type="row.required ? 'success' : 'info'" size="small">{{ row.required ? '是' : '否' }}</el-tag>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <template #footer>
        <el-button @click="detailVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import {
  createSurvey,
  deleteSurvey,
  getSurvey,
  getSurveyStatistics,
  getSurveys,
  publishSurvey,
  type SurveyCreateData,
  type SurveyItem,
  type SurveyStatistics,
  type SurveyQuery,
} from '@/api/survey'

// ─── 列表 ─────────────────────────────────────────────
const list = ref<SurveyItem[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive<SurveyQuery>({ page: 1, page_size: 20 })

async function loadList() {
  loading.value = true
  try {
    const res = await getSurveys(filter)
    list.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function onReset() {
  Object.assign(filter, { page: 1, page_size: 20, survey_type: null, status: null })
  loadList()
}

function statusTag(s: number) {
  const map: Record<number, '' | 'success' | 'info' | 'warning'> = { 0: 'info', 1: 'success', 2: 'warning' }
  return map[s] ?? ''
}

function typeLabel(t: string) {
  return { radio: '单选', slider: '评分', textarea: '文本' }[t] ?? t
}

async function onDelete(id: number) {
  try {
    await ElMessageBox.confirm('确认删除该问卷？删除后不可恢复。', '提示', { type: 'warning' })
    await deleteSurvey(id)
    ElMessage.success('删除成功')
    loadList()
  } catch { /* 用户取消 */ }
}

async function onPublish(id: number) {
  try {
    await ElMessageBox.confirm('确认发布该问卷？发布后答卷端即可提交。', '提示', { type: 'info' })
    await publishSurvey(id)
    ElMessage.success('问卷已发布')
    loadList()
  } catch { /* 用户取消 */ }
}

// ─── 新建问卷 ──────────────────────────────────────────
const createVisible = ref(false)
const creating = ref(false)
const createFormRef = ref<FormInstance>()
const createForm = reactive<SurveyCreateData>({
  title: '',
  survey_type: 'outpatient',
  description: '',
  questions: [{ question_text: '', question_type: 'radio', options: ['非常满意', '满意', '一般', '不满意'], required: true, weight: 1.0 }],
  start_date: '',
  end_date: '',
  anonymity: 1,
})
const createRules = computed(() => ({
  title: [{ required: true, message: '请输入问卷标题', trigger: 'blur' }],
  survey_type: [{ required: true, message: '请选择问卷类型', trigger: 'change' }],
}))

function openCreateDialog() {
  Object.assign(createForm, {
    title: '', survey_type: 'outpatient', description: '',
    questions: [{ question_text: '', question_type: 'radio', options: ['非常满意', '满意', '一般', '不满意'], required: true, weight: 1.0 }],
    start_date: '', end_date: '', anonymity: 1,
  })
  createVisible.value = true
}

function addQuestion() {
  createForm.questions.push({ question_text: '', question_type: 'radio', options: ['选项1', '选项2'], required: true, weight: 1.0 })
}

function removeQuestion(idx: number) {
  createForm.questions.splice(idx, 1)
}

async function onCreate() {
  const ok = await createFormRef.value?.validate().catch(() => false)
  if (!ok) return
  // 校验题目不能为空
  if (!createForm.questions.length || createForm.questions.some(q => !q.question_text)) {
    ElMessage.warning('请完整填写所有题目')
    return
  }
  creating.value = true
  try {
    await createSurvey(createForm)
    ElMessage.success('问卷创建成功')
    createVisible.value = false
    loadList()
  } finally {
    creating.value = false
  }
}

// ─── 详情 ──────────────────────────────────────────────
const detailVisible = ref(false)
const detail = ref<any>(null)
async function viewDetail(id: number) {
  detail.value = await getSurvey(id)
  detailVisible.value = true
}

// ─── 统计 ──────────────────────────────────────────────
const statVisible = ref(false)
const statLoading = ref(false)
const statData = ref<SurveyStatistics>({ survey_id: 0, survey_name: '', survey_type: '', total_responses: 0, statistics: [] })
const pieChartRefs = ref<HTMLElement[]>([])

watch(statVisible, async (val) => {
  if (!val) return
  // 清空旧图表实例
  pieChartRefs.value = []
})

async function viewStatistics(id: number) {
  statLoading.value = true
  statVisible.value = true
  try {
    statData.value = await getSurveyStatistics(id)
    // 等 DOM 渲染完再初始化图表
    await new Promise(r => setTimeout(r, 100))
    initPieCharts()
  } finally {
    statLoading.value = false
  }
}

// 统计弹窗内的饼图实例（卸载/重开时 dispose，防止泄漏）
let statCharts: echarts.ECharts[] = []

function initPieCharts() {
  const distStats = statData.value.statistics?.filter(s => s.question_type === 'radio' && Object.keys(s.distribution).length > 0) || []
  distStats.forEach((item, i) => {
    const el = pieChartRefs.value[i]
    if (!el) return
    const chart = echarts.init(el)
    statCharts.push(chart)
    const data = Object.entries(item.distribution).map(([name, value]) => ({ name, value }))
    chart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: 0, textStyle: { fontSize: 11 } },
      color: ['#5b6ef5', '#06b6d4', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6'],
      series: [{
        type: 'pie',
        radius: ['30%', '60%'],
        center: ['50%', '45%'],
        itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
        label: { show: false },
        data,
      }],
    })
  })
}

onMounted(loadList)

// 重开统计前清掉旧图表实例；组件卸载时兜底 dispose
function disposeStatCharts() {
  statCharts.forEach((c) => c.dispose())
  statCharts = []
}
watch(statVisible, (v) => { if (!v) disposeStatCharts() })
onUnmounted(disposeStatCharts)
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.header-actions { display: flex; gap: 8px; }
.filter-form { margin-bottom: 16px; }
.count-num { font-weight: 600; color: #5b6ef5; }
.mt-2 { margin-top: 8px; }
.mt-4 { margin-top: 16px; }
.mb-4 { margin-bottom: 16px; }
.text-center { text-align: center; line-height: 40px; }
.text-muted { color: #94a3b8; font-size: 13px; }
.form-tip { color: #94a3b8; font-size: 12px; margin-left: 8px; }

/* 题目编辑器 */
.questions-editor { width: 100%; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; background: #f8fafc; }
.question-item { border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; margin-bottom: 12px; background: #fff; }
.question-header { display: flex; align-items: center; gap: 8px; }
.question-index { font-weight: 600; color: #5b6ef5; min-width: 40px; }
.options-editor { margin-top: 8px; padding-left: 8px; }
.option-row { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }

/* 统计 */
.stat-content { min-height: 120px; }
.stat-block { border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; margin-bottom: 12px; background: #fff; }
.stat-block-title { font-weight: 600; margin-bottom: 8px; color: #1e293b; }
.stat-block-body { display: flex; flex-direction: column; gap: 8px; }
.mini-chart { width: 200px; height: 160px; }
.dist-list { display: flex; flex-direction: column; gap: 6px; }
.dist-row { display: flex; align-items: center; gap: 8px; }
.dist-label { width: 80px; font-size: 13px; flex-shrink: 0; }
.dist-val { font-size: 12px; color: #64748b; min-width: 60px; }
.stat-count { font-size: 12px; color: #94a3b8; margin-top: 4px; }
.section-title { font-weight: 600; margin-bottom: 8px; color: #1e293b; }
</style>
