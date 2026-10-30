<template>
  <div class="incident-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>不良事件管理</span>
          <el-button type="primary" :icon="Plus" @click="openReport">上报事件</el-button>
        </div>
      </template>

      <!-- 统计卡片 -->
      <el-row :gutter="12" class="stats-row">
        <el-col :xs="24" :sm="12" :lg="6">
          <el-card shadow="hover"><el-statistic title="事件总数" :value="statistics.total" /></el-card>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="6">
          <el-card shadow="hover"><el-statistic title="I/II级事件" :value="level12Count" /></el-card>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="6">
          <el-card shadow="hover"><el-statistic title="已整改" :value="statistics.status_distribution?.['3'] || 0" /></el-card>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="6">
          <el-card shadow="hover"><el-statistic title="待处理" :value="pendingCount" /></el-card>
        </el-col>
      </el-row>

      <!-- 筛选 -->
      <el-form :inline="true" class="filter-form">
        <el-form-item label="事件类型">
          <el-select v-model="filter.incident_type" placeholder="全部" clearable style="width: 140px">
            <el-option v-for="(name, code) in typeMap" :key="code" :label="name" :value="code" />
          </el-select>
        </el-form-item>
        <el-form-item label="事件级别">
          <el-select v-model="filter.incident_level" placeholder="全部" clearable style="width: 100px">
            <el-option label="I级" :value="1" />
            <el-option label="II级" :value="2" />
            <el-option label="III级" :value="3" />
            <el-option label="IV级" :value="4" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filter.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="已上报" :value="0" />
            <el-option label="调查中" :value="1" />
            <el-option label="待整改" :value="2" />
            <el-option label="已整改" :value="3" />
            <el-option label="已归档" :value="4" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filter.keyword" placeholder="事件编号/描述" clearable style="width: 200px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadList">查询</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="report_no" label="事件编号" width="180" />
        <el-table-column prop="incident_type_name" label="类型" width="100" />
        <el-table-column prop="incident_level_name" label="级别" width="80">
          <template #default="{ row }">
            <el-tag :type="levelTagType(row.incident_level)" size="small">{{ row.incident_level_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="dept_name" label="科室" width="100" />
        <el-table-column prop="physician_name" label="涉事医师" width="100">
          <template #default="{ row }">{{ row.physician_name || (row.is_anonymous === 1 ? '匿名' : '-') }}</template>
        </el-table-column>
        <el-table-column prop="occur_time" label="发生时间" width="160">
          <template #default="{ row }">{{ formatTime(row.occur_time) }}</template>
        </el-table-column>
        <el-table-column prop="description" label="事件描述" min-width="200" show-overflow-tooltip />
        <el-table-column prop="status_name" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="viewDetail(row)">详情</el-button>
            <el-button v-if="row.status === 0" size="small" type="warning" link @click="openInvestigate(row)">调查</el-button>
            <el-button v-if="row.status === 1" size="small" type="success" link @click="onDispatch(row)">派发整改</el-button>
            <el-button v-if="row.status === 2" size="small" type="success" link @click="openRectify(row)">提交整改</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        class="mt-3"
        v-model:current-page="filter.page"
        v-model:page-size="filter.page_size"
        :total="filter.total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadList"
        @current-change="loadList"
      />
    </el-card>

    <!-- 上报对话框 -->
    <el-dialog v-model="reportDialog.visible" title="上报不良事件" width="640px">
      <el-form :model="reportDialog.form" label-width="100px" ref="reportFormRef" :rules="reportRules">
        <el-form-item label="匿名上报">
          <el-switch v-model="reportDialog.form.is_anonymous" :active-value="1" :inactive-value="0" />
          <span class="ml-2 text-tip">{{ reportDialog.form.is_anonymous === 1 ? '系统不记录上报人' : '记录当前登录用户' }}</span>
        </el-form-item>
        <el-form-item label="科室ID" prop="dept_id">
          <el-input-number v-model="reportDialog.form.dept_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="涉事医师">
          <el-input-number v-model="reportDialog.form.physician_id" :min="1" controls-position="right" style="width: 200px" placeholder="可选" />
        </el-form-item>
        <el-form-item label="事件类型" prop="incident_type">
          <el-select v-model="reportDialog.form.incident_type" placeholder="选择类型" style="width: 100%">
            <el-option v-for="(name, code) in typeMap" :key="code" :label="name" :value="code" />
          </el-select>
        </el-form-item>
        <el-form-item label="事件级别" prop="incident_level">
          <el-radio-group v-model="reportDialog.form.incident_level">
            <el-radio :value="1">I级 警告</el-radio>
            <el-radio :value="2">II级 不良</el-radio>
            <el-radio :value="3">III级 未遂</el-radio>
            <el-radio :value="4">IV级 隐患</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="发生时间" prop="occur_time">
          <el-date-picker v-model="reportDialog.form.occur_time" type="datetime" value-format="YYYY-MM-DDTHH:mm:ssZ" style="width: 100%" />
        </el-form-item>
        <el-form-item label="事件描述" prop="description">
          <el-input v-model="reportDialog.form.description" type="textarea" :rows="3" placeholder="详细描述事件经过" />
        </el-form-item>
        <el-form-item label="患者影响">
          <el-input v-model="reportDialog.form.patient_influence" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="紧急措施">
          <el-input v-model="reportDialog.form.immediate_measure" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="reportDialog.visible = false">取消</el-button>
        <el-button type="primary" @click="submitReport" :loading="reporting">提交上报</el-button>
      </template>
    </el-dialog>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailDrawer.visible" title="事件详情" size="50%">
      <el-descriptions :column="2" border v-if="detailDrawer.data">
        <el-descriptions-item label="事件编号">{{ detailDrawer.data.report_no }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ detailDrawer.data.status_name }}</el-descriptions-item>
        <el-descriptions-item label="事件类型">{{ detailDrawer.data.incident_type_name }}</el-descriptions-item>
        <el-descriptions-item label="事件级别">{{ detailDrawer.data.incident_level_name }}</el-descriptions-item>
        <el-descriptions-item label="发生时间">{{ formatTime(detailDrawer.data.occur_time) }}</el-descriptions-item>
        <el-descriptions-item label="上报时间">{{ formatTime(detailDrawer.data.created_at) }}</el-descriptions-item>
        <el-descriptions-item label="科室">{{ detailDrawer.data.dept_name }}</el-descriptions-item>
        <el-descriptions-item label="涉事医师">{{ detailDrawer.data.physician_name || '匿名' }}</el-descriptions-item>
        <el-descriptions-item label="事件描述" :span="2">{{ detailDrawer.data.description }}</el-descriptions-item>
        <el-descriptions-item label="患者影响" :span="2">{{ detailDrawer.data.patient_influence || '-' }}</el-descriptions-item>
        <el-descriptions-item label="紧急措施" :span="2">{{ detailDrawer.data.immediate_measure || '-' }}</el-descriptions-item>
        <el-descriptions-item label="调查结论" :span="2">{{ detailDrawer.data.investigation_result || '-' }}</el-descriptions-item>
        <el-descriptions-item label="根因分析" :span="2">{{ detailDrawer.data.root_cause || '-' }}</el-descriptions-item>
        <el-descriptions-item label="整改方案" :span="2">{{ detailDrawer.data.rectification_plan || '-' }}</el-descriptions-item>
        <el-descriptions-item label="整改时间">{{ formatTime(detailDrawer.data.rectified_at) }}</el-descriptions-item>
      </el-descriptions>
    </el-drawer>

    <!-- 调查对话框 -->
    <el-dialog v-model="investigateDialog.visible" title="启动调查" width="540px">
      <el-form :model="investigateDialog.form" label-width="100px">
        <el-form-item label="调查结论">
          <el-input v-model="investigateDialog.form.investigation_result" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="根因分析">
          <el-input v-model="investigateDialog.form.root_cause" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="investigateDialog.visible = false">取消</el-button>
        <el-button type="primary" @click="submitInvestigate" :loading="investigating">提交</el-button>
      </template>
    </el-dialog>

    <!-- 整改对话框 -->
    <el-dialog v-model="rectifyDialog.visible" title="提交整改方案" width="540px">
      <el-form :model="rectifyDialog.form" label-width="100px">
        <el-form-item label="整改方案" required>
          <el-input v-model="rectifyDialog.form.rectification_plan" type="textarea" :rows="4" placeholder="详细说明整改措施和计划" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="rectifyDialog.visible = false">取消</el-button>
        <el-button type="primary" @click="submitRectify" :loading="rectifying">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  getIncidents,
  reportIncident,
  getIncident,
  investigateIncident,
  dispatchIncident,
  rectifyIncident,
  getIncidentStatistics,
  type Incident,
  type IncidentStatistics,
} from '@/api/quality'

const typeMap: Record<string, string> = {
  medication: '用药错误',
  surgery: '手术事件',
  transfusion: '输血事件',
  fall: '跌倒坠床',
  infection: '院感事件',
  safety: '安全事件',
  equipment: '医疗器械',
  environment: '环境事件',
  other: '其他',
}

const loading = ref(false)
const list = ref<Incident[]>([])
const statistics = ref<IncidentStatistics>({
  level_distribution: {},
  type_distribution: [],
  status_distribution: {},
  total: 0,
})

const level12Count = computed(() => {
  const ld = statistics.value.level_distribution
  return (ld['1'] || 0) + (ld['2'] || 0)
})
const pendingCount = computed(() => {
  const sd = statistics.value.status_distribution
  return (sd['0'] || 0) + (sd['1'] || 0) + (sd['2'] || 0)
})

const filter = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  incident_type: '' as string,
  incident_level: undefined as number | undefined,
  status: undefined as number | undefined,
  keyword: '',
})

function levelTagType(level: number) {
  return level <= 2 ? 'danger' : level === 3 ? 'warning' : 'info'
}
function statusTagType(status: number) {
  const map: Record<number, string> = { 0: 'info', 1: 'warning', 2: 'danger', 3: 'success', 4: '' }
  return map[status] || 'info'
}
function formatTime(s: string | null) {
  if (!s) return '-'
  return s.replace('T', ' ').replace(/\+00:00$/, '').replace(/\.\d+/, '')
}

async function loadList() {
  loading.value = true
  try {
    const params: Record<string, any> = { page: filter.page, page_size: filter.page_size }
    if (filter.incident_type) params.incident_type = filter.incident_type
    if (filter.incident_level !== undefined) params.incident_level = filter.incident_level
    if (filter.status !== undefined) params.status = filter.status
    if (filter.keyword) params.keyword = filter.keyword
    const res = await getIncidents(params)
    const data = res
    list.value = data.items || []
    filter.total = data.total || 0
  } finally {
    loading.value = false
  }
}

async function loadStatistics() {
  const res = await getIncidentStatistics()
  statistics.value = res
}

// 上报
const reportDialog = reactive({
  visible: false,
  form: {
    is_anonymous: 0,
    dept_id: 1,
    physician_id: undefined as number | undefined,
    incident_type: '',
    incident_level: 3,
    occur_time: '',
    description: '',
    patient_influence: '',
    immediate_measure: '',
  },
})
const reporting = ref(false)
const reportFormRef = ref<FormInstance>()
const reportRules = {
  dept_id: [{ required: true, message: '请输入科室ID', trigger: 'blur' }],
  incident_type: [{ required: true, message: '请选择事件类型', trigger: 'change' }],
  incident_level: [{ required: true, message: '请选择事件级别', trigger: 'change' }],
  occur_time: [{ required: true, message: '请选择发生时间', trigger: 'change' }],
  description: [{ required: true, message: '请输入事件描述', trigger: 'blur' }],
}

function openReport() {
  reportDialog.form = {
    is_anonymous: 0,
    dept_id: 1,
    physician_id: undefined,
    incident_type: '',
    incident_level: 3,
    occur_time: new Date().toISOString(),
    description: '',
    patient_influence: '',
    immediate_measure: '',
  }
  reportDialog.visible = true
}

async function submitReport() {
  await reportFormRef.value?.validate()
  reporting.value = true
  try {
    await reportIncident(reportDialog.form)
    ElMessage.success('上报成功')
    reportDialog.visible = false
    loadList()
    loadStatistics()
  } finally {
    reporting.value = false
  }
}

// 详情
const detailDrawer = reactive({ visible: false, data: null as Incident | null })
async function viewDetail(row: Incident) {
  const res = await getIncident(row.id)
  detailDrawer.data = res
  detailDrawer.visible = true
}

// 调查
const investigateDialog = reactive({
  visible: false,
  incidentId: 0,
  form: { investigation_result: '', root_cause: '' },
})
const investigating = ref(false)
function openInvestigate(row: Incident) {
  investigateDialog.incidentId = row.id
  investigateDialog.form = { investigation_result: '', root_cause: '' }
  investigateDialog.visible = true
}
async function submitInvestigate() {
  investigating.value = true
  try {
    await investigateIncident(investigateDialog.incidentId, investigateDialog.form)
    ElMessage.success('调查已启动')
    investigateDialog.visible = false
    loadList()
    loadStatistics()
  } finally {
    investigating.value = false
  }
}

// 整改
const rectifyDialog = reactive({
  visible: false,
  incidentId: 0,
  form: { rectification_plan: '' },
})
const rectifying = ref(false)
function openRectify(row: Incident) {
  rectifyDialog.incidentId = row.id
  rectifyDialog.form = { rectification_plan: '' }
  rectifyDialog.visible = true
}

// 派发整改：调查中(1) → 待整改(2)
async function onDispatch(row: Incident) {
  try {
    await ElMessageBox.confirm('确认将该事件派发整改？派发后责任科室进入待整改状态。', '提示', { type: 'info' })
    await dispatchIncident(row.id, {})
    ElMessage.success('整改已派发')
    loadList()
    loadStatistics()
  } catch { /* 用户取消 */ }
}
async function submitRectify() {
  if (!rectifyDialog.form.rectification_plan) {
    ElMessage.warning('请填写整改方案')
    return
  }
  rectifying.value = true
  try {
    await rectifyIncident(rectifyDialog.incidentId, rectifyDialog.form)
    ElMessage.success('整改已提交')
    rectifyDialog.visible = false
    loadList()
    loadStatistics()
  } finally {
    rectifying.value = false
  }
}

onMounted(() => {
  loadList()
  loadStatistics()
})
</script>

<style scoped>
.card-header { display: flex; justify-content: space-between; align-items: center; }
.stats-row { margin-bottom: 8px; }
.filter-form { margin-bottom: 12px; }
.mt-3 { margin-top: 12px; }
.ml-2 { margin-left: 8px; }
.text-tip { color: #909399; font-size: 12px; }
</style>
