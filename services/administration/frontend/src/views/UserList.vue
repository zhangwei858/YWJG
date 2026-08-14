<template>
  <div class="page-card">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="query.keyword"
        placeholder="用户名 / 姓名"
        clearable
        style="width: 220px"
        @keyup.enter="loadData"
      />
      <el-select v-model="query.role_id" placeholder="角色" clearable style="width: 160px">
        <el-option
          v-for="r in roleOptions"
          :key="r.id"
          :label="r.role_name"
          :value="r.id"
        />
      </el-select>
      <el-select v-model="query.status" placeholder="状态" clearable style="width: 120px">
        <el-option label="启用" :value="1" />
        <el-option label="禁用" :value="0" />
      </el-select>
      <el-button type="primary" :icon="Search" @click="loadData">查询</el-button>
      <el-button :icon="Refresh" @click="resetQuery">重置</el-button>
    </div>

    <!-- 工具栏 -->
    <div class="table-operations">
      <el-button type="primary" :icon="Plus" @click="handleCreate">新建用户</el-button>
    </div>

    <!-- 表格 -->
    <el-table :data="tableData" v-loading="loading" stripe border>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="username" label="用户名" width="140" />
      <el-table-column prop="real_name" label="姓名" width="120" />
      <el-table-column prop="role_code" label="角色" width="120">
        <template #default="{ row }">{{ row.role_name || row.role_code || '-' }}</template>
      </el-table-column>
      <el-table-column prop="dept_name" label="科室" width="120" />
      <el-table-column prop="phone" label="手机号" width="130" />
      <el-table-column prop="email" label="邮箱" min-width="160" show-overflow-tooltip />
      <el-table-column label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="row.status === 1 ? 'success' : 'danger'" size="small">
            {{ row.status === 1 ? '启用' : '禁用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="last_login_at" label="最后登录" width="170">
        <template #default="{ row }">
          {{ row.last_login_at ? formatDateTime(row.last_login_at) : '-' }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="handleEdit(row)">编辑</el-button>
          <el-button
            link
            :type="row.status === 1 ? 'warning' : 'success'"
            @click="handleToggleStatus(row)"
          >
            {{ row.status === 1 ? '禁用' : '启用' }}
          </el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <el-pagination
      v-model:current-page="query.page"
      v-model:page-size="query.page_size"
      :total="total"
      :page-sizes="[10, 20, 50, 100]"
      layout="total, sizes, prev, pager, next, jumper"
      @change="loadData"
      style="margin-top: 20px; justify-content: flex-end;"
    />

    <!-- 新建/编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="500px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="100px">
        <el-form-item label="用户名" prop="username" v-if="!form.id">
          <el-input v-model="form.username" placeholder="请输入用户名" />
        </el-form-item>
        <el-form-item label="姓名" prop="real_name">
          <el-input v-model="form.real_name" placeholder="请输入姓名" />
        </el-form-item>
        <el-form-item label="密码" prop="password" v-if="!form.id">
          <el-input v-model="form.password" type="password" placeholder="请输入密码" show-password />
        </el-form-item>
        <el-form-item label="角色" prop="role_id">
          <el-select v-model="form.role_id" placeholder="请选择角色" style="width: 100%">
            <el-option
              v-for="r in roleOptions"
              :key="r.id"
              :label="r.role_name"
              :value="r.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="科室">
          <el-select v-model="form.dept_id" placeholder="请选择科室" clearable style="width: 100%">
            <el-option
              v-for="d in deptOptions"
              :key="d.id"
              :label="d.dept_name"
              :value="d.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="手机号">
          <el-input v-model="form.phone" placeholder="请输入手机号" />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="form.email" placeholder="请输入邮箱" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { listUsers, createUser, updateUser, changeUserStatus, deleteUser } from '@/api/user'
import request from '@/utils/request'

const loading = ref(false)
const tableData = ref<any[]>([])
const total = ref(0)
const dialogVisible = ref(false)
const dialogTitle = computed(() => form.value.id ? '编辑用户' : '新建用户')
const submitting = ref(false)
const formRef = ref<FormInstance>()

const query = reactive({
  keyword: '',
  role_id: undefined as number | undefined,
  status: undefined as number | undefined,
  page: 1,
  page_size: 20,
})

const form = reactive<any>({
  id: undefined,
  username: '',
  real_name: '',
  password: '',
  role_id: undefined,
  dept_id: undefined,
  phone: '',
  email: '',
})

const formRules: FormRules = {
  real_name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  role_id: [{ required: true, message: '请选择角色', trigger: 'change' }],
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }, { min: 8, message: '密码不少于8位', trigger: 'blur' }],
}

const roleOptions = ref<any[]>([])
const deptOptions = ref<any[]>([])

async function loadData() {
  loading.value = true
  try {
    const res: any = await listUsers(query)
    tableData.value = res.items || []
    total.value = res.total || 0
  } catch (e) {
    console.error('加载用户列表失败', e)
  } finally {
    loading.value = false
  }
}

async function loadRoles() {
  try {
    const res: any = await request.get('/roles')
    roleOptions.value = res.items || []
  } catch (e) {
    console.error('加载角色列表失败', e)
  }
}

async function loadDepts() {
  try {
    const res: any = await request.get('/departments')
    deptOptions.value = res.items || []
  } catch (e) {
    console.error('加载科室列表失败', e)
  }
}

function resetQuery() {
  query.keyword = ''
  query.role_id = undefined
  query.status = undefined
  query.page = 1
  loadData()
}

function handleCreate() {
  Object.assign(form, { id: undefined, username: '', real_name: '', password: '', role_id: undefined, dept_id: undefined, phone: '', email: '' })
  dialogVisible.value = true
}

function handleEdit(row: any) {
  Object.assign(form, { id: row.id, username: row.username, real_name: row.real_name, role_id: row.role_id, dept_id: row.dept_id, phone: row.phone, email: row.email, password: '' })
  dialogVisible.value = true
}

async function handleSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      if (form.id) {
        const updateData: any = { real_name: form.real_name, role_id: form.role_id, dept_id: form.dept_id, phone: form.phone, email: form.email }
        await updateUser(form.id, updateData)
        ElMessage.success('更新成功')
      } else {
        await createUser({ ...form, role_id: form.role_id, dept_id: form.dept_id })
        ElMessage.success('创建成功')
      }
      dialogVisible.value = false
      loadData()
    } catch (e: any) {
      ElMessage.error(e.message || '操作失败')
    } finally {
      submitting.value = false
    }
  })
}

async function handleToggleStatus(row: any) {
  const newStatus = row.status === 1 ? 0 : 1
  try {
    await changeUserStatus(row.id, newStatus)
    ElMessage.success(newStatus === 1 ? '已启用' : '已禁用')
    loadData()
  } catch (e: any) {
    ElMessage.error(e.message || '操作失败')
  }
}

async function handleDelete(row: any) {
  try {
    await ElMessageBox.confirm(`确定要删除用户 "${row.real_name}" 吗？`, '提示', { type: 'warning' })
    await deleteUser(row.id)
    ElMessage.success('删除成功')
    loadData()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e.message || '删除失败')
  }
}

function formatDateTime(ts: string) {
  if (!ts) return '-'
  const d = new Date(ts)
  return d.toLocaleString('zh-CN', { hour12: false })
}

onMounted(() => {
  loadData()
  loadRoles()
  loadDepts()
})
</script>

<style scoped>
.page-card {
  background: #fff;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}
.search-bar {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}
.table-operations {
  margin-bottom: 16px;
}
</style>
