<template>
  <div class="page-card">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="query.keyword"
        placeholder="姓名 / 工号 / 执业证号"
        clearable
        style="width: 240px"
        @keyup.enter="loadData"
      />
      <el-select v-model="query.dept_id" placeholder="科室" clearable style="width: 160px">
        <el-option
          v-for="d in deptOptions"
          :key="d.id"
          :label="d.dept_name"
          :value="d.id"
        />
      </el-select>
      <el-select v-model="query.title_code" placeholder="职称" clearable style="width: 140px">
        <el-option label="主任医师" value="081" />
        <el-option label="副主任医师" value="071" />
        <el-option label="主治医师" value="061" />
        <el-option label="住院医师" value="051" />
      </el-select>
      <el-select v-model="query.status" placeholder="状态" clearable style="width: 120px">
        <el-option label="在职" :value="1" />
        <el-option label="离职" :value="2" />
        <el-option label="休假" :value="3" />
        <el-option label="停职" :value="4" />
      </el-select>
      <el-button type="primary" :icon="Search" @click="loadData">查询</el-button>
      <el-button :icon="Refresh" @click="resetQuery">重置</el-button>
    </div>

    <!-- 工具栏 -->
    <div class="table-operations">
      <el-button
        v-if="auth.hasPerm('physician:create')"
        type="primary"
        :icon="Plus"
        @click="handleCreate"
      >新建医师</el-button>
      <el-upload
        v-if="auth.hasPerm('physician:import')"
        :show-file-list="false"
        :before-upload="handleImport"
        accept=".xlsx,.xls"
      >
        <el-button :icon="Upload">批量导入</el-button>
      </el-upload>
      <el-button
        v-if="auth.hasPerm('physician:export')"
        :icon="Download"
        @click="handleExport"
      >导出</el-button>
    </div>

    <!-- 表格 -->
    <el-table :data="tableData" v-loading="loading" stripe border>
      <el-table-column prop="physician_code" label="工号" width="140" />
      <el-table-column prop="name" label="姓名" width="100" />
      <el-table-column label="性别" width="70" align="center">
        <template #default="{ row }">{{ row.gender_text || (row.gender === 1 ? '男' : '女') }}</template>
      </el-table-column>
      <el-table-column prop="dept_name" label="科室" min-width="120" />
      <el-table-column prop="title_name" label="职称" width="110" />
      <el-table-column prop="practice_scope" label="执业范围" min-width="120" show-overflow-tooltip />
      <el-table-column label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="row.status === 1 ? 'success' : row.status === 2 ? 'info' : 'warning'" size="small">
            {{ row.status_text || statusMap[row.status] || '-' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="hire_date" label="入职日期" width="120">
        <template #default="{ row }">{{ formatDate(row.hire_date) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="handleEdit(row)">编辑</el-button>
          <el-dropdown v-if="auth.hasPerm('physician:status:change')" @command="(cmd: string) => handleStatusChange(row, cmd)">
            <el-button link type="warning" size="small">变更状态<el-icon class="el-icon--right"><ArrowDown /></el-icon></el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="3" :disabled="row.status === 3">休假</el-dropdown-item>
                <el-dropdown-item command="4" :disabled="row.status === 4">停职</el-dropdown-item>
                <el-dropdown-item command="2" :disabled="row.status === 2">离职</el-dropdown-item>
                <el-dropdown-item command="1" :disabled="row.status === 1">恢复在职</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div class="pagination-wrapper">
      <el-pagination
        v-model:current-page="query.page"
        v-model:page-size="query.page_size"
        :page-sizes="[10, 20, 50, 100]"
        :total="total"
        layout="total, sizes, prev, pager, next, jumper"
        @size-change="loadData"
        @current-change="loadData"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus, Upload, Download, ArrowDown } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import {
  listPhysicians,
  changePhysicianStatus,
  type Physician,
  type PhysicianQuery,
} from '@/api/physician'
import { listDepartmentsFlat, type Department } from '@/api/department'
import { formatDate } from '@/utils/format'
import request from '@/utils/request'

const router = useRouter()
const auth = useAuthStore()

const loading = ref(false)
const tableData = ref<Physician[]>([])
const total = ref(0)
const deptOptions = ref<Department[]>([])

const statusMap: Record<number, string> = { 1: '在职', 2: '离职', 3: '休假', 4: '停职' }

const query = reactive<PhysicianQuery>({
  keyword: '',
  dept_id: undefined,
  title_code: '',
  status: undefined,
  page: 1,
  page_size: 20,
})

async function loadData() {
  loading.value = true
  try {
    const res = await listPhysicians(query)
    tableData.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function resetQuery() {
  query.keyword = ''
  query.dept_id = undefined
  query.title_code = ''
  query.status = undefined
  query.page = 1
  loadData()
}

function handleCreate() {
  router.push('/physicians/0/edit')
}

function handleEdit(row: Physician) {
  router.push(`/physicians/${row.id}/edit`)
}

async function handleStatusChange(row: Physician, newStatus: string) {
  try {
    const reason = await ElMessageBox.prompt(
      `确定将医师【${row.name}】状态变更为【${statusMap[+newStatus]}】吗？`,
      '状态变更',
      { inputPlaceholder: '变更原因（可选）', type: 'warning' },
    )
    await changePhysicianStatus(row.id, +newStatus, reason.value)
    ElMessage.success('状态已变更')
    loadData()
  } catch (e) {
    // 取消
  }
}

async function handleImport(file: File): Promise<boolean> {
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res: any = await request.post('/physicians/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    ElMessage.success(`导入完成：成功 ${res.success} 条，失败 ${res.failed} 条`)
    if (res.failed > 0) {
      console.table(res.errors)
    }
    loadData()
  } catch (e) {
    ElMessage.error('导入失败')
  }
  return false  // 阻止 el-upload 默认上传
}

function handleExport() {
  const params = new URLSearchParams()
  Object.entries(query).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') params.append(k, String(v))
  })
  const token = localStorage.getItem('access_token') || ''
  const url = `/api/v1/physicians/export?${params.toString()}`
  // 通过 fetch 携带 token
  fetch(url, { headers: { Authorization: `Bearer ${token}` } })
    .then((res) => res.blob())
    .then((blob) => {
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = 'physicians.xlsx'
      a.click()
      URL.revokeObjectURL(a.href)
      ElMessage.success('导出成功')
    })
    .catch(() => ElMessage.error('导出失败'))
}

onMounted(async () => {
  deptOptions.value = await listDepartmentsFlat()
  await loadData()
})
</script>

<style scoped>
.pagination-wrapper {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>
