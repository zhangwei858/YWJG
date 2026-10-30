<template>
  <div class="supervision-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>督导检查管理</span>
          <el-button type="primary" :icon="Plus" @click="showCreateDialog = true">新建计划</el-button>
        </div>
      </template>

      <!-- 统计卡片 -->
      <el-row :gutter="12" class="stats-row">
        <el-col :xs="24" :sm="12" :lg="6">
          <el-card shadow="hover"><el-statistic title="督导计划数" :value="stats.planCount" /></el-card>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="6">
          <el-card shadow="hover"><el-statistic title="待整改记录" :value="statistics.pending_rectification" /></el-card>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="6">
          <el-card shadow="hover"><el-statistic title="检查总数" :value="statistics.total_checked" /></el-card>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="6">
          <el-card shadow="hover"><el-statistic title="合格率(%)" :value="statistics.pass_rate" :precision="2" /></el-card>
        </el-col>
      </el-row>

      <el-tabs v-model="activeTab" class="mt-4" @tab-change="onTabChange">
        <!-- 督导计划 -->
        <el-tab-pane label="督导计划" name="plans">
          <el-table :data="plans" v-loading="loading" stripe>
            <el-table-column prop="id" label="ID" width="60" />
            <el-table-column prop="plan_name" label="计划名称" min-width="200" />
            <el-table-column prop="check_type_name" label="检查类型" width="120" />
            <el-table-column prop="frequency" label="频次" width="90">
              <template #default="{ row }">
                <el-tag size="small">{{ frequencyMap[row.frequency] || row.frequency }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="start_date" label="开始日期" width="120" />
            <el-table-column prop="end_date" label="结束日期" width="120" />
            <el-table-column prop="status" label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 1 ? 'success' : 'info'" size="small">{{ row.status_name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="100" fixed="right">
              <template #default="{ row }">
                <el-button size="small" link @click="toggleStatus(row)">{{ row.status === 1 ? '停用' : '启用' }}</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 督导记录 -->
        <el-tab-pane label="督导记录" name="records">
          <el-form :inline="true" class="filter-form">
            <el-form-item label="科室">
              <el-input v-model="filter.dept_id" placeholder="科室ID" clearable style="width: 100px" />
            </el-form-item>
            <el-form-item label="状态">
              <el-select v-model="filter.status" placeholder="全部" clearable style="width: 140px">
                <el-option label="待执行" :value="0" />
                <el-option label="执行中" :value="1" />
                <el-option label="待整改" :value="2" />
                <el-option label="已整改" :value="3" />
                <el-option label="已归档" :value="4" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="loadRecords">查询</el-button>
            </el-form-item>
          </el-form>

          <el-table :data="records" v-loading="loadingRecords" stripe>
            <el-table-column prop="id" label="ID" width="60" />
            <el-table-column prop="plan_name" label="所属计划" min-width="160" />
            <el-table-column prop="physician_name" label="受检医师" width="100" />
            <el-table-column prop="dept_name" label="科室" width="100" />
            <el-table-column prop="check_type_name" label="检查类型" width="120" />
            <el-table-column prop="check_date" label="检查日期" width="120" />
            <el-table-column prop="result_name" label="结果" width="90">
              <template #default="{ row }">
                <el-tag v-if="row.result" :type="resultTagType(row.result)" size="small">{{ row.result_name }}</el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column prop="status_name" label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="rectification_deadline" label="整改截止" width="120" />
            <el-table-column label="操作" width="200" fixed="right">
              <template #default="{ row }">
                <el-button v-if="row.status === 0 || row.status === 1" size="small" type="primary" link @click="openExecute(row)">执行</el-button>
                <el-button v-if="row.status === 2" size="small" type="warning" link @click="openRectify(row)">整改</el-button>
                <el-button v-if="row.status === 3" size="small" type="success" link @click="openVerify(row)">复核</el-button>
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
            @size-change="loadRecords"
            @current-change="loadRecords"
          />
        </el-tab-pane>

        <!-- 待整改 -->
        <el-tab-pane label="待整改列表" name="pending">
          <el-table :data="pendingList" v-loading="loadingPending" stripe>
            <el-table-column prop="id" label="ID" width="60" />
            <el-table-column prop="plan_name" label="所属计划" min-width="160" />
            <el-table-column prop="physician_name" label="受检医师" width="100" />
            <el-table-column prop="dept_name" label="科室" width="100" />
            <el-table-column prop="result_name" label="结果" width="90" />
            <el-table-column prop="issue_desc" label="问题描述" min-width="200" show-overflow-tooltip />
            <el-table-column prop="rectification_deadline" label="整改截止" width="120" />
            <el-table-column label="逾期" width="80">
              <template #default="{ row }">
                <el-tag v-if="row.is_overdue" type="danger" size="small">逾期</el-tag>
                <el-tag v-else type="success" size="small">正常</el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- 新建计划对话框 -->
    <el-dialog v-model="showCreateDialog" title="新建督导计划" width="560px">
      <el-form :model="createForm" label-width="100px" ref="createFormRef" :rules="createRules">
        <el-form-item label="计划名称" prop="plan_name">
          <el-input v-model="createForm.plan_name" placeholder="如：2026年交接班制度督导检查" />
        </el-form-item>
        <el-form-item label="检查类型" prop="check_type">
          <el-select v-model="createForm.check_type" placeholder="选择检查类型" style="width: 100%">
            <el-option label="交接班制度" value="handover" />
            <el-option label="三级查房" value="rounds_tier3" />
            <el-option label="疑难病例讨论" value="difficult_case" />
            <el-option label="术前讨论" value="preop_discussion" />
            <el-option label="死亡病例讨论" value="death_discussion" />
          </el-select>
        </el-form-item>
        <el-form-item label="频次" prop="frequency">
          <el-select v-model="createForm.frequency" style="width: 100%">
            <el-option label="每日" value="daily" />
            <el-option label="每周" value="weekly" />
            <el-option label="每月" value="monthly" />
            <el-option label="一次性" value="one_time" />
          </el-select>
        </el-form-item>
        <el-form-item label="开始日期" prop="start_date">
          <el-date-picker v-model="createForm.start_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="结束日期">
          <el-date-picker v-model="createForm.end_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="submitCreate" :loading="creating">创建</el-button>
      </template>
    </el-dialog>

    <!-- 执行检查对话框 -->
    <el-dialog v-model="executeDialog.visible" title="执行督导检查" width="480px">
      <el-form :model="executeDialog.form" label-width="100px">
        <el-form-item label="检查结果" required>
          <el-radio-group v-model="executeDialog.form.result">
            <el-radio :value="1">合格</el-radio>
            <el-radio :value="2">不合格</el-radio>
            <el-radio :value="3">部分合格</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="问题描述" v-if="executeDialog.form.result !== 1">
          <el-input v-model="executeDialog.form.issue_desc" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="整改截止" v-if="executeDialog.form.result !== 1">
          <el-date-picker v-model="executeDialog.form.rectification_deadline" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="executeDialog.visible = false">取消</el-button>
        <el-button type="primary" @click="submitExecute" :loading="executing">提交</el-button>
      </template>
    </el-dialog>

    <!-- 整改对话框 -->
    <el-dialog v-model="rectifyDialog.visible" title="提交整改报告" width="500px">
      <el-form :model="rectifyDialog.form" label-width="100px">
        <el-form-item label="整改结果" required>
          <el-input v-model="rectifyDialog.form.rectification_result" type="textarea" :rows="4" placeholder="详细描述整改措施和结果" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="rectifyDialog.visible = false">取消</el-button>
        <el-button type="primary" @click="submitRectifyForm" :loading="rectifying">提交</el-button>
      </template>
    </el-dialog>

    <!-- 复核对话框 -->
    <el-dialog v-model="verifyDialog.visible" title="整改复核" width="400px">
      <el-form label-width="80px">
        <el-form-item label="复核结果" required>
          <el-radio-group v-model="verifyDialog.passed">
            <el-radio :value="true">通过</el-radio>
            <el-radio :value="false">退回整改</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="verifyDialog.visible = false">取消</el-button>
        <el-button type="primary" @click="submitVerify" :loading="verifying">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  getSupervisionPlans,
  createSupervisionPlan,
  toggleSupervisionPlan,
  getSupervisionRecords,
  executeSupervisionRecord,
  submitRectification,
  verifyRectification,
  getPendingRectifications,
  getSupervisionStatistics,
  type SupervisionPlan,
  type SupervisionRecord,
  type SupervisionStatistics,
} from '@/api/quality'

const frequencyMap: Record<string, string> = {
  daily: '每日',
  weekly: '每周',
  monthly: '每月',
  one_time: '一次性',
}

const activeTab = ref<'plans' | 'records' | 'pending'>('plans')
const loading = ref(false)
const loadingRecords = ref(false)
const loadingPending = ref(false)

const plans = ref<SupervisionPlan[]>([])
const records = ref<SupervisionRecord[]>([])
const pendingList = ref<any[]>([])

const statistics = ref<SupervisionStatistics>({
  status_distribution: {},
  type_distribution: [],
  pass_rate: 0,
  total_checked: 0,
  pending_rectification: 0,
})

const stats = reactive({ planCount: 0 })

const filter = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  dept_id: '' as string | number,
  status: undefined as number | undefined,
})

// 创建计划
const showCreateDialog = ref(false)
const creating = ref(false)
const createFormRef = ref<FormInstance>()
const createForm = reactive({
  plan_name: '',
  check_type: '',
  frequency: 'weekly',
  start_date: '',
  end_date: '',
})
const createRules = {
  plan_name: [{ required: true, message: '请输入计划名称', trigger: 'blur' }],
  check_type: [{ required: true, message: '请选择检查类型', trigger: 'change' }],
  frequency: [{ required: true, message: '请选择频次', trigger: 'change' }],
  start_date: [{ required: true, message: '请选择开始日期', trigger: 'change' }],
}

// 执行检查
const executeDialog = reactive({
  visible: false,
  recordId: 0,
  form: {
    result: 1,
    issue_desc: '',
    rectification_deadline: '',
  },
})
const executing = ref(false)

// 整改
const rectifyDialog = reactive({
  visible: false,
  recordId: 0,
  form: { rectification_result: '' },
})
const rectifying = ref(false)

// 复核
const verifyDialog = reactive({
  visible: false,
  recordId: 0,
  passed: true,
})
const verifying = ref(false)

function resultTagType(result: number) {
  return result === 1 ? 'success' : result === 2 ? 'danger' : 'warning'
}
function statusTagType(status: number) {
  const map: Record<number, string> = { 0: 'info', 1: 'warning', 2: 'danger', 3: 'success', 4: '' }
  return map[status] || 'info'
}

async function loadPlans() {
  loading.value = true
  try {
    const res = await getSupervisionPlans()
    plans.value = res || []
    stats.planCount = plans.value.length
  } finally {
    loading.value = false
  }
}

async function loadStatistics() {
  const res = await getSupervisionStatistics()
  statistics.value = res
}

async function loadRecords() {
  loadingRecords.value = true
  try {
    const params: Record<string, any> = {
      page: filter.page,
      page_size: filter.page_size,
    }
    if (filter.dept_id) params.dept_id = filter.dept_id
    if (filter.status !== undefined) params.status = filter.status
    const res = await getSupervisionRecords(params)
    const data = res
    records.value = data.items || []
    filter.total = data.total || 0
  } finally {
    loadingRecords.value = false
  }
}

async function loadPending() {
  loadingPending.value = true
  try {
    const res = await getPendingRectifications()
    pendingList.value = res || []
  } finally {
    loadingPending.value = false
  }
}

async function toggleStatus(row: SupervisionPlan) {
  const newStatus = row.status === 1 ? 0 : 1
  await toggleSupervisionPlan(row.id, newStatus)
  ElMessage.success('操作成功')
  loadPlans()
}

async function submitCreate() {
  await createFormRef.value?.validate()
  creating.value = true
  try {
    await createSupervisionPlan(createForm)
    ElMessage.success('创建成功')
    showCreateDialog.value = false
    Object.assign(createForm, { plan_name: '', check_type: '', frequency: 'weekly', start_date: '', end_date: '' })
    loadPlans()
  } finally {
    creating.value = false
  }
}

function openExecute(row: SupervisionRecord) {
  executeDialog.recordId = row.id
  executeDialog.form = { result: 1, issue_desc: '', rectification_deadline: '' }
  executeDialog.visible = true
}

async function submitExecute() {
  executing.value = true
  try {
    await executeSupervisionRecord(executeDialog.recordId, executeDialog.form)
    ElMessage.success('执行成功')
    executeDialog.visible = false
    loadRecords()
    loadStatistics()
  } finally {
    executing.value = false
  }
}

function openRectify(row: SupervisionRecord) {
  rectifyDialog.recordId = row.id
  rectifyDialog.form = { rectification_result: '' }
  rectifyDialog.visible = true
}

async function submitRectifyForm() {
  if (!rectifyDialog.form.rectification_result) {
    ElMessage.warning('请填写整改结果')
    return
  }
  rectifying.value = true
  try {
    await submitRectification(rectifyDialog.recordId, rectifyDialog.form)
    ElMessage.success('整改已提交')
    rectifyDialog.visible = false
    loadRecords()
  } finally {
    rectifying.value = false
  }
}

function openVerify(row: SupervisionRecord) {
  verifyDialog.recordId = row.id
  verifyDialog.passed = true
  verifyDialog.visible = true
}

async function submitVerify() {
  verifying.value = true
  try {
    await verifyRectification(verifyDialog.recordId, { passed: verifyDialog.passed })
    ElMessage.success(verifyDialog.passed ? '已通过' : '已退回')
    verifyDialog.visible = false
    loadRecords()
    loadStatistics()
  } finally {
    verifying.value = false
  }
}

function onTabChange(name: string | number) {
  if (name === 'records' && records.value.length === 0) loadRecords()
  if (name === 'pending' && pendingList.value.length === 0) loadPending()
}

onMounted(() => {
  loadPlans()
  loadStatistics()
})
</script>

<style scoped>
.card-header { display: flex; justify-content: space-between; align-items: center; }
.stats-row { margin-bottom: 8px; }
.filter-form { margin-bottom: 12px; }
.mt-3 { margin-top: 12px; }
.mt-4 { margin-top: 16px; }
</style>
