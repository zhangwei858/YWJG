<template>
  <div class="page-card">
    <div class="flex-between mb-md">
      <h2>用户管理</h2>
      <el-button
        v-if="auth.hasPerm('system:user:manage')"
        type="primary"
        :icon="Plus"
        @click="handleAdd"
      >新建用户</el-button>
    </div>

    <div class="search-bar">
      <el-input v-model="query.keyword" placeholder="用户名/姓名" clearable style="width: 200px" @keyup.enter="loadData" />
      <el-select v-model="query.role_id" placeholder="角色" clearable style="width: 160px" @change="loadData">
        <el-option v-for="r in roles" :key="r.id" :label="r.role_name" :value="r.id" />
      </el-select>
      <el-button type="primary" :icon="Search" @click="loadData">查询</el-button>
    </div>

    <el-table :data="tableData" v-loading="loading" stripe border>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="username" label="用户名" width="120" />
      <el-table-column prop="real_name" label="姓名" width="120" />
      <el-table-column prop="role_name" label="角色" width="120" />
      <el-table-column prop="dept_name" label="科室" min-width="120" />
      <el-table-column prop="phone" label="手机号" width="140" />
      <el-table-column prop="email" label="邮箱" min-width="180" show-overflow-tooltip />
      <el-table-column label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="row.status === 1 ? 'success' : 'danger'" size="small">
            {{ row.status === 1 ? '启用' : '禁用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="last_login_at" label="最后登录" width="160">
        <template #default="{ row }">{{ formatDateTime(row.last_login_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="handleEdit(row)">编辑</el-button>
          <el-button
            link
            :type="row.status === 1 ? 'warning' : 'success'"
            size="small"
            @click="toggleStatus(row)"
          >{{ row.status === 1 ? '禁用' : '启用' }}</el-button>
          <el-button
            v-if="row.id !== auth.user?.id"
            link
            type="danger"
            size="small"
            @click="handleDelete(row)"
          >删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="pagination-wrapper">
      <el-pagination
        v-model:current-page="query.page"
        v-model:page-size="query.page_size"
        :total="total"
        layout="total, prev, pager, next"
        @current-change="loadData"
      />
    </div>

    <!-- 编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑用户' : '新建用户'" width="500px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" :disabled="isEdit" />
        </el-form-item>
        <el-form-item v-if="!isEdit" label="密码" prop="password">
          <el-input v-model="form.password" type="password" show-password />
        </el-form-item>
        <el-form-item label="姓名" prop="real_name">
          <el-input v-model="form.real_name" />
        </el-form-item>
        <el-form-item label="角色" prop="role_id">
          <el-select v-model="form.role_id" style="width: 100%">
            <el-option v-for="r in roles" :key="r.id" :label="r.role_name" :value="r.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="科室">
          <el-select v-model="form.dept_id" clearable filterable style="width: 100%">
            <el-option v-for="d in depts" :key="d.id" :label="d.dept_name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="手机号">
          <el-input v-model="form.phone" />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="form.email" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { listUsers, createUser, updateUser, changeUserStatus, deleteUser, type User } from '@/api/user'
import { listRoles, type Role } from '@/api/role'
import { listDepartmentsFlat, type Department } from '@/api/department'
import { formatDateTime } from '@/utils/format'

const auth = useAuthStore()

const loading = ref(false)
const tableData = ref<User[]>([])
const total = ref(0)
const roles = ref<Role[]>([])
const depts = ref<Department[]>([])

const query = reactive({ keyword: '', role_id: undefined as number | undefined, page: 1, page_size: 20 })

const dialogVisible = ref(false)
const saving = ref(false)
const formRef = ref<FormInstance>()
const isEdit = ref(false)
const form = reactive({
  id: 0,
  username: '',
  password: '',
  real_name: '',
  role_id: undefined as number | undefined,
  dept_id: undefined as number | undefined,
  phone: '',
  email: '',
})

const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }, { min: 8, message: '至少 8 位', trigger: 'blur' }],
  real_name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  role_id: [{ required: true, message: '请选择角色', trigger: 'change' }],
}

async function loadData() {
  loading.value = true
  try {
    const res: any = await listUsers(query)
    tableData.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function handleAdd() {
  isEdit.value = false
  Object.assign(form, { id: 0, username: '', password: '', real_name: '', role_id: undefined, dept_id: undefined, phone: '', email: '' })
  dialogVisible.value = true
}

function handleEdit(row: User) {
  isEdit.value = true
  Object.assign(form, {
    id: row.id, username: row.username, password: '', real_name: row.real_name,
    role_id: row.role_id, dept_id: row.dept_id, phone: row.phone || '', email: row.email || '',
  })
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    saving.value = true
    if (isEdit.value) {
      await updateUser(form.id, {
        real_name: form.real_name,
        role_id: form.role_id,
        dept_id: form.dept_id,
        phone: form.phone,
        email: form.email,
      })
      ElMessage.success('更新成功')
    } else {
      await createUser(form)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    loadData()
  } catch (e: any) {
    if (e?.message) ElMessage.error(e.message)
  } finally {
    saving.value = false
  }
}

async function toggleStatus(row: User) {
  try {
    await ElMessageBox.confirm(`确定${row.status === 1 ? '禁用' : '启用'}用户【${row.username}】吗？`, '提示', { type: 'warning' })
    await changeUserStatus(row.id, row.status === 1 ? 0 : 1)
    ElMessage.success('状态已更新')
    loadData()
  } catch {}
}

async function handleDelete(row: User) {
  try {
    await ElMessageBox.confirm(`确定删除用户【${row.username}】吗？`, '提示', { type: 'warning' })
    await deleteUser(row.id)
    ElMessage.success('已删除')
    loadData()
  } catch {}
}

onMounted(async () => {
  roles.value = await listRoles()
  depts.value = await listDepartmentsFlat()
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
