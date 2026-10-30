<template>
  <div class="schedule-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>排班管理</span>
          <div>
            <el-button type="primary" :icon="Plus" @click="openCreate">新建排班</el-button>
            <el-button :icon="Refresh" @click="loadList">刷新</el-button>
          </div>
        </div>
      </template>

      <el-tabs v-model="activeTab" @tab-change="onTabChange">
        <!-- 排班管理 -->
        <el-tab-pane label="排班列表" name="schedules">
          <el-form :inline="true" class="filter-form">
            <el-form-item label="科室">
              <el-input-number v-model="filter.dept_id" :min="1" controls-position="right" style="width: 130px" />
            </el-form-item>
            <el-form-item label="医师">
              <el-input-number v-model="filter.physician_id" :min="1" controls-position="right" style="width: 130px" />
            </el-form-item>
            <el-form-item label="班次">
              <el-select v-model="filter.shift_type" placeholder="全部" clearable style="width: 120px">
                <el-option label="上午" value="morning" />
                <el-option label="下午" value="afternoon" />
                <el-option label="夜班" value="night" />
                <el-option label="值班" value="oncall" />
              </el-select>
            </el-form-item>
            <el-form-item label="开始日期">
              <el-date-picker v-model="filter.start_date" type="date" value-format="YYYY-MM-DD" style="width: 150px" />
            </el-form-item>
            <el-form-item label="结束日期">
              <el-date-picker v-model="filter.end_date" type="date" value-format="YYYY-MM-DD" style="width: 150px" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="onSearch">查询</el-button>
              <el-button @click="onReset">重置</el-button>
            </el-form-item>
          </el-form>

          <el-table :data="list" v-loading="loading" stripe>
            <el-table-column prop="id" label="ID" width="60" />
            <el-table-column prop="physician_name" label="医师" width="100" />
            <el-table-column prop="physician_code" label="工号" width="100" />
            <el-table-column prop="dept_name" label="科室" width="120" />
            <el-table-column prop="schedule_date" label="日期" width="120" />
            <el-table-column prop="shift_type_name" label="班次" width="80">
              <template #default="{ row }">
                <el-tag size="small">{{ row.shift_type_name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="status_name" label="状态" width="80">
              <template #default="{ row }">
                <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="substitute_name" label="替班医师" width="100" />
            <el-table-column prop="remark" label="备注" min-width="120" show-overflow-tooltip />
            <el-table-column label="操作" width="160" fixed="right">
              <template #default="{ row }">
                <el-button size="small" link @click="openEdit(row)">编辑</el-button>
                <el-button size="small" type="danger" link @click="onDelete(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>

          <el-pagination
            class="mt-4"
            v-model:current-page="filter.page"
            v-model:page-size="filter.page_size"
            :total="total"
            :page-sizes="[10, 20, 50, 100]"
            layout="total, sizes, prev, pager, next"
            @size-change="loadList"
            @current-change="loadList"
          />
        </el-tab-pane>

        <!-- 我的排班 -->
        <el-tab-pane label="我的排班" name="my">
          <el-table :data="myList" v-loading="loadingMy" stripe>
            <el-table-column prop="schedule_date" label="日期" width="120" />
            <el-table-column prop="shift_type_name" label="班次" width="80">
              <template #default="{ row }">
                <el-tag size="small">{{ row.shift_type_name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="dept_name" label="科室" width="120" />
            <el-table-column prop="status_name" label="状态" width="80">
              <template #default="{ row }">
                <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="substitute_name" label="替班医师" width="100" />
            <el-table-column prop="remark" label="备注" min-width="200" show-overflow-tooltip />
          </el-table>
        </el-tab-pane>

        <!-- 住院总医师 -->
        <el-tab-pane label="住院总医师" name="residency">
          <div style="margin-bottom: 12px">
            <el-button type="primary" :icon="Plus" @click="openResidencyApply">提交住院总申请</el-button>
          </div>
          <el-form :inline="true" class="filter-form">
            <el-form-item label="状态">
              <el-select v-model="residencyFilter.status" placeholder="全部" clearable style="width: 140px">
                <el-option label="待审批" :value="0" />
                <el-option label="已批准" :value="1" />
                <el-option label="已拒绝" :value="2" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="loadResidency">查询</el-button>
            </el-form-item>
          </el-form>
          <el-table :data="residencyList" v-loading="loadingResidency" stripe>
            <el-table-column prop="id" label="ID" width="60" />
            <el-table-column prop="physician_name" label="医师" width="100" />
            <el-table-column prop="physician_code" label="工号" width="100" />
            <el-table-column prop="dept_name" label="科室" width="120" />
            <el-table-column prop="start_date" label="开始日期" width="120" />
            <el-table-column prop="end_date" label="结束日期" width="120" />
            <el-table-column prop="status_name" label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="residencyStatusTag(row.status)" size="small">{{ row.status_name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="approver_name" label="审批人" width="100" />
            <el-table-column prop="approved_at" label="审批时间" width="170" />
            <el-table-column label="操作" width="120" fixed="right">
              <template #default="{ row }">
                <el-button v-if="row.status === 0" size="small" type="primary" link @click="openResidencyApprove(row)">审批</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-pagination
            class="mt-4"
            v-model:current-page="residencyFilter.page"
            v-model:page-size="residencyFilter.page_size"
            :total="residencyTotal"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            @size-change="loadResidency"
            @current-change="loadResidency"
          />
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- 排班创建/编辑对话框 -->
    <el-dialog v-model="formVisible" :title="editingId ? '编辑排班' : '新建排班'" width="560px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="医师" prop="physician_id">
          <el-input-number v-model="form.physician_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="科室">
          <el-input-number v-model="form.dept_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="日期" prop="schedule_date">
          <el-date-picker v-model="form.schedule_date" type="date" value-format="YYYY-MM-DD" style="width: 200px" />
        </el-form-item>
        <el-form-item label="班次" prop="shift_type">
          <el-select v-model="form.shift_type" style="width: 200px">
            <el-option label="上午" value="morning" />
            <el-option label="下午" value="afternoon" />
            <el-option label="夜班" value="night" />
            <el-option label="值班" value="oncall" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="form.status" style="width: 200px">
            <el-option label="正常" :value="1" />
            <el-option label="替班" :value="2" />
            <el-option label="请假" :value="3" />
          </el-select>
        </el-form-item>
        <el-form-item label="替班医师">
          <el-input-number v-model="form.substitute_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" maxlength="256" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">确定</el-button>
      </template>
    </el-dialog>

    <!-- 住院总申请对话框 -->
    <el-dialog v-model="residencyApplyVisible" title="提交住院总申请" width="500px">
      <el-form ref="resFormRef" :model="resForm" :rules="resRules" label-width="100px">
        <el-form-item label="医师" prop="physician_id">
          <el-input-number v-model="resForm.physician_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="科室">
          <el-input-number v-model="resForm.dept_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="开始日期" prop="start_date">
          <el-date-picker v-model="resForm.start_date" type="date" value-format="YYYY-MM-DD" style="width: 200px" />
        </el-form-item>
        <el-form-item label="结束日期" prop="end_date">
          <el-date-picker v-model="resForm.end_date" type="date" value-format="YYYY-MM-DD" style="width: 200px" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="residencyApplyVisible = false">取消</el-button>
        <el-button type="primary" :loading="submittingRes" @click="submitResidency">提交申请</el-button>
      </template>
    </el-dialog>

    <!-- 住院总审批对话框 -->
    <el-dialog v-model="residencyApproveVisible" title="住院总申请审批" width="500px">
      <el-form label-width="80px">
        <el-form-item label="医师">{{ currentResidency?.physician_name }}</el-form-item>
        <el-form-item label="任期">{{ currentResidency?.start_date }} 至 {{ currentResidency?.end_date }}</el-form-item>
        <el-form-item label="审批结果">
          <el-radio-group v-model="resApproveForm.approved">
            <el-radio :value="true">批准</el-radio>
            <el-radio :value="false">拒绝</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="审批意见">
          <el-input v-model="resApproveForm.approve_comment" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="residencyApproveVisible = false">取消</el-button>
        <el-button type="primary" @click="submitResidencyApprove">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import {
  getSchedules, getMySchedule, createSchedule, updateSchedule, deleteSchedule,
  getResidencies, applyResidency, approveResidency,
  type Schedule, type Residency, type ScheduleFormData,
} from '@/api/schedule'

const activeTab = ref('schedules')

// 排班
const list = ref<Schedule[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1, page_size: 20,
  dept_id: undefined as number | undefined,
  physician_id: undefined as number | undefined,
  start_date: '', end_date: '', shift_type: '',
})

// 我的排班
const myList = ref<Schedule[]>([])
const loadingMy = ref(false)

// 住院总
const residencyList = ref<Residency[]>([])
const loadingResidency = ref(false)
const residencyTotal = ref(0)
const residencyFilter = reactive({
  page: 1, page_size: 10,
  status: undefined as number | undefined,
})

// 排班表单
const formVisible = ref(false)
const editingId = ref<number | null>(null)
const submitting = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({
  physician_id: undefined as number | undefined,
  dept_id: undefined as number | undefined,
  schedule_date: '',
  shift_type: 'morning' as ScheduleFormData['shift_type'],
  status: 1,
  substitute_id: undefined as number | undefined,
  remark: '',
})
const rules = {
  physician_id: [{ required: true, message: '请输入医师ID', trigger: 'blur' }],
  schedule_date: [{ required: true, message: '请选择日期', trigger: 'change' }],
  shift_type: [{ required: true, message: '请选择班次', trigger: 'change' }],
}

// 住院总表单
const residencyApplyVisible = ref(false)
const submittingRes = ref(false)
const resFormRef = ref<FormInstance>()
const resForm = reactive({
  physician_id: undefined as number | undefined,
  dept_id: undefined as number | undefined,
  start_date: '', end_date: '',
})
const resRules = {
  physician_id: [{ required: true, message: '请输入医师ID', trigger: 'blur' }],
  start_date: [{ required: true, message: '请选择开始日期', trigger: 'change' }],
  end_date: [{ required: true, message: '请选择结束日期', trigger: 'change' }],
}

// 住院总审批
const residencyApproveVisible = ref(false)
const currentResidency = ref<Residency | null>(null)
const resApproveForm = reactive({ approved: true, approve_comment: '' })

function statusTagType(status: number) {
  return ({ 1: 'success', 2: 'warning', 3: 'info' } as const)[status] || 'info'
}
function residencyStatusTag(status: number) {
  return ({ 0: 'warning', 1: 'success', 2: 'danger' } as const)[status] || 'info'
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getSchedules({
      page: filter.page, page_size: filter.page_size,
      dept_id: filter.dept_id, physician_id: filter.physician_id,
      start_date: filter.start_date || undefined, end_date: filter.end_date || undefined,
      shift_type: filter.shift_type || undefined,
    })
    list.value = res?.items || []
    total.value = res?.total || 0
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

async function loadMy() {
  loadingMy.value = true
  try {
    const res: any = await getMySchedule()
    myList.value = res || []
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loadingMy.value = false
  }
}

async function loadResidency() {
  loadingResidency.value = true
  try {
    const res: any = await getResidencies({
      page: residencyFilter.page, page_size: residencyFilter.page_size,
      status: residencyFilter.status,
    })
    residencyList.value = res?.items || []
    residencyTotal.value = res?.total || 0
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loadingResidency.value = false
  }
}

function onTabChange(name: string | number) {
  if (name === 'my') loadMy()
  if (name === 'residency') loadResidency()
}

function onSearch() { filter.page = 1; loadList() }
function onReset() {
  filter.dept_id = undefined
  filter.physician_id = undefined
  filter.start_date = ''
  filter.end_date = ''
  filter.shift_type = ''
  filter.page = 1
  loadList()
}

function openCreate() {
  editingId.value = null
  form.physician_id = undefined
  form.dept_id = undefined
  form.schedule_date = ''
  form.shift_type = 'morning'
  form.status = 1
  form.substitute_id = undefined
  form.remark = ''
  formVisible.value = true
}

function openEdit(row: Schedule) {
  editingId.value = row.id
  form.physician_id = row.physician_id
  form.dept_id = row.dept_id || undefined
  form.schedule_date = row.schedule_date
  form.shift_type = row.shift_type as ScheduleFormData['shift_type']
  form.status = row.status
  form.substitute_id = row.substitute_id || undefined
  form.remark = row.remark
  formVisible.value = true
}

async function submitForm() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      const payload = {
        physician_id: form.physician_id!,
        dept_id: form.dept_id,
        schedule_date: form.schedule_date,
        shift_type: form.shift_type as 'morning' | 'afternoon' | 'night' | 'oncall',
        status: form.status,
        substitute_id: form.substitute_id,
        remark: form.remark || undefined,
      }
      if (editingId.value) {
        await updateSchedule(editingId.value, payload)
        ElMessage.success('排班已更新')
      } else {
        await createSchedule(payload)
        ElMessage.success('排班已创建')
      }
      formVisible.value = false
      loadList()
    } catch (e: any) {
      ElMessage.error(e.message || '操作失败')
    } finally {
      submitting.value = false
    }
  })
}

async function onDelete(row: Schedule) {
  try {
    await ElMessageBox.confirm(`确认删除 ${row.physician_name} ${row.schedule_date} ${row.shift_type_name} 排班？`, '确认', { type: 'warning' })
    await deleteSchedule(row.id)
    ElMessage.success('已删除')
    loadList()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e.message || '删除失败')
  }
}

function openResidencyApply() {
  resForm.physician_id = undefined
  resForm.dept_id = undefined
  resForm.start_date = ''
  resForm.end_date = ''
  residencyApplyVisible.value = true
}

async function submitResidency() {
  if (!resFormRef.value) return
  await resFormRef.value.validate(async (valid) => {
    if (!valid) return
    if (resForm.end_date <= resForm.start_date) {
      ElMessage.warning('结束日期必须晚于开始日期')
      return
    }
    submittingRes.value = true
    try {
      await applyResidency({
        physician_id: resForm.physician_id!,
        dept_id: resForm.dept_id,
        start_date: resForm.start_date,
        end_date: resForm.end_date,
      })
      ElMessage.success('申请已提交')
      residencyApplyVisible.value = false
      loadResidency()
    } catch (e: any) {
      ElMessage.error(e.message || '提交失败')
    } finally {
      submittingRes.value = false
    }
  })
}

function openResidencyApprove(row: Residency) {
  currentResidency.value = row
  resApproveForm.approved = true
  resApproveForm.approve_comment = ''
  residencyApproveVisible.value = true
}

async function submitResidencyApprove() {
  if (!currentResidency.value) return
  try {
    await approveResidency(currentResidency.value.id, {
      approved: resApproveForm.approved,
      approve_comment: resApproveForm.approve_comment,
    })
    ElMessage.success('审批完成')
    residencyApproveVisible.value = false
    loadResidency()
  } catch (e: any) {
    ElMessage.error(e.message || '审批失败')
  }
}

onMounted(loadList)
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filter-form {
  margin-bottom: 12px;
}
.mt-4 {
  margin-top: 16px;
  justify-content: flex-end;
}
</style>
