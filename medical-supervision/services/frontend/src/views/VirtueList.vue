<template>
  <div class="virtue-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>医德医风登记</span>
          <el-button type="primary" :icon="Plus" @click="openCreate">登记事件</el-button>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="事件类型">
          <el-select v-model="filter.event_type" placeholder="全部" clearable style="width: 140px">
            <el-option v-for="(name, code) in eventTypeMap" :key="code" :label="name" :value="code" />
          </el-select>
        </el-form-item>
        <el-form-item label="医师ID">
          <el-input v-model="filter.physician_id" placeholder="可选" clearable style="width: 120px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadList">查询</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="physician_name" label="医师" width="100" />
        <el-table-column prop="physician_code" label="工号" width="140" />
        <el-table-column prop="dept_name" label="科室" width="120" />
        <el-table-column prop="event_type_name" label="类型" width="100">
          <template #default="{ row }">
            <el-tag :type="eventTagType(row.event_type)" size="small">{{ row.event_type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="event_date" label="事件日期" width="120" />
        <el-table-column prop="description" label="描述" min-width="240" show-overflow-tooltip />
        <el-table-column prop="created_at" label="登记时间" width="160">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="danger" link @click="remove(row)">删除</el-button>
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

    <!-- 登记对话框 -->
    <el-dialog v-model="createDialog.visible" title="登记医德医风事件" width="540px">
      <el-form :model="createDialog.form" label-width="100px" ref="createFormRef" :rules="createRules">
        <el-form-item label="医师ID" prop="physician_id">
          <el-input-number v-model="createDialog.form.physician_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="科室ID">
          <el-input-number v-model="createDialog.form.dept_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="事件类型" prop="event_type">
          <el-select v-model="createDialog.form.event_type" placeholder="选择类型" style="width: 100%">
            <el-option v-for="(name, code) in eventTypeMap" :key="code" :label="name" :value="code" />
          </el-select>
        </el-form-item>
        <el-form-item label="事件日期" prop="event_date">
          <el-date-picker v-model="createDialog.form.event_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="事件描述">
          <el-input v-model="createDialog.form.description" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog.visible = false">取消</el-button>
        <el-button type="primary" @click="submitCreate" :loading="creating">登记</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { getVirtues, createVirtue, deleteVirtue, type Virtue } from '@/api/quality'

const eventTypeMap: Record<string, string> = {
  banner: '锦旗',
  thank_letter: '感谢信',
  refuse_red_envelope: '拒收红包',
  complaint: '投诉',
}

const loading = ref(false)
const list = ref<Virtue[]>([])

const filter = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  event_type: '' as string,
  physician_id: '' as string | number,
})

function eventTagType(type: string) {
  if (type === 'complaint') return 'danger'
  if (type === 'refuse_red_envelope') return 'success'
  return 'primary'
}

function formatTime(s: string | null) {
  if (!s) return '-'
  return s.replace('T', ' ').replace(/\+00:00$/, '').replace(/\.\d+/, '')
}

async function loadList() {
  loading.value = true
  try {
    const params: Record<string, any> = { page: filter.page, page_size: filter.page_size }
    if (filter.event_type) params.event_type = filter.event_type
    if (filter.physician_id) params.physician_id = filter.physician_id
    const res = await getVirtues(params)
    const data = res
    list.value = data.items || []
    filter.total = data.total || 0
  } finally {
    loading.value = false
  }
}

// 登记
const createDialog = reactive({
  visible: false,
  form: {
    physician_id: 1,
    dept_id: 1,
    event_type: '',
    event_date: '',
    description: '',
  },
})
const creating = ref(false)
const createFormRef = ref<FormInstance>()
const createRules = {
  physician_id: [{ required: true, message: '请输入医师ID', trigger: 'blur' }],
  event_type: [{ required: true, message: '请选择事件类型', trigger: 'change' }],
  event_date: [{ required: true, message: '请选择事件日期', trigger: 'change' }],
}

function openCreate() {
  createDialog.form = {
    physician_id: 1,
    dept_id: 1,
    event_type: '',
    event_date: new Date().toISOString().slice(0, 10),
    description: '',
  }
  createDialog.visible = true
}

async function submitCreate() {
  await createFormRef.value?.validate()
  creating.value = true
  try {
    await createVirtue(createDialog.form as any)
    ElMessage.success('登记成功')
    createDialog.visible = false
    loadList()
  } finally {
    creating.value = false
  }
}

async function remove(row: Virtue) {
  await ElMessageBox.confirm(`确认删除该${row.event_type_name}记录？`, '提示', { type: 'warning' })
  await deleteVirtue(row.id)
  ElMessage.success('已删除')
  loadList()
}

onMounted(() => {
  loadList()
})
</script>

<style scoped>
.card-header { display: flex; justify-content: space-between; align-items: center; }
.filter-form { margin-bottom: 12px; }
.mt-3 { margin-top: 12px; }
</style>
