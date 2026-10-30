<template>
  <div class="page-card">
    <div class="flex-between mb-md">
      <h2>角色管理</h2>
      <el-button type="primary" :icon="Plus" @click="handleAdd">新建角色</el-button>
    </div>

    <el-table :data="tableData" v-loading="loading" stripe border>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="role_code" label="角色代码" width="140" />
      <el-table-column prop="role_name" label="角色名称" width="160" />
      <el-table-column prop="description" label="描述" min-width="200" show-overflow-tooltip />
      <el-table-column prop="level" label="级别" width="80" align="center" />
      <el-table-column label="系统内置" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="row.is_system ? 'warning' : 'info'" size="small">
            {{ row.is_system ? '是' : '否' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="user_count" label="用户数" width="90" align="center" />
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="handleEditPerms(row)">配置权限</el-button>
          <el-button
            link
            type="primary"
            size="small"
            :disabled="row.is_system"
            :title="row.is_system ? '系统内置角色不可编辑' : ''"
            @click="handleEdit(row)"
          >编辑</el-button>
          <el-button
            link
            type="danger"
            size="small"
            :disabled="row.is_system"
            :title="row.is_system ? '系统内置角色不可删除' : ''"
            @click="handleDelete(row)"
          >删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 权限配置弹窗 -->
    <el-dialog v-model="permDialog" title="配置权限" width="600px">
      <div v-if="currentRole" class="mb-md">
        <strong>角色：</strong>{{ currentRole.role_name }}（{{ currentRole.role_code }}）
      </div>
      <el-transfer
        v-model="selectedPerms"
        :data="permTransferData"
        :titles="['可分配权限', '已分配权限']"
        :props="{ key: 'key', label: 'label' }"
        filterable
        filter-placeholder="搜索权限"
      />
      <template #footer>
        <el-button @click="permDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSavePerms">保存</el-button>
      </template>
    </el-dialog>

    <!-- 新建/编辑弹窗（UACA-025：补齐角色维护闭环） -->
    <el-dialog v-model="formDialog" :title="isEdit ? '编辑角色' : '新建角色'" width="500px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="角色代码" prop="role_code">
          <el-input v-model="form.role_code" :disabled="isEdit" placeholder="小写字母开头，仅 a-z0-9_，2-32 位" />
        </el-form-item>
        <el-form-item label="角色名称" prop="role_name">
          <el-input v-model="form.role_name" />
        </el-form-item>
        <el-form-item label="级别" prop="level">
          <el-input-number v-model="form.level" :min="0" :max="100" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="2" maxlength="256" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  listRoles,
  getRole,
  createRole,
  updateRole,
  deleteRole,
  updateRolePermissions,
  listPermissions,
  type Role,
} from '@/api/role'

const loading = ref(false)
const tableData = ref<Role[]>([])
const permDialog = ref(false)
const saving = ref(false)
const currentRole = ref<Role | null>(null)
const selectedPerms = ref<string[]>([])
const allPerms = ref<any[]>([])

const formDialog = ref(false)
const isEdit = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({
  id: 0,
  role_code: '',
  role_name: '',
  description: '',
  level: 0,
})

const rules: FormRules = {
  role_code: [
    { required: true, message: '请输入角色代码', trigger: 'blur' },
    { pattern: /^[a-z][a-z0-9_]{1,31}$/, message: '小写字母开头，仅含小写字母/数字/下划线，2-32 位', trigger: 'blur' },
  ],
  role_name: [
    { required: true, message: '请输入角色名称', trigger: 'blur' },
    { validator: (_r, v: string, cb) => (v && v.trim() ? cb() : cb(new Error('角色名称不能为空白'))), trigger: 'blur' },
  ],
}

const permTransferData = computed(() =>
  allPerms.value.map((p) => ({
    key: p.perm_code,
    label: `[${p.module}] ${p.perm_name} (${p.perm_code})`,
  })),
)

async function loadData() {
  loading.value = true
  try {
    tableData.value = await listRoles()
  } finally {
    loading.value = false
  }
}

async function handleEditPerms(role: Role) {
  currentRole.value = role
  const detail = await getRole(role.id)
  // UACA-025：穿梭框左侧使用全量权限清单，右侧默认值来自角色已分配权限
  try {
    const all = await listPermissions()
    allPerms.value = all || []
  } catch {
    allPerms.value = detail.permissions || []
  }
  selectedPerms.value = (detail.permissions || []).map((p: any) => p.perm_code)
  permDialog.value = true
}

async function handleSavePerms() {
  if (!currentRole.value) return
  // UACA-025：内置角色权限不可清空（后端同口径拦截，前端先给明确提示）
  if (currentRole.value.is_system && selectedPerms.value.length === 0) {
    ElMessage.warning('系统内置角色权限不可清空')
    return
  }
  saving.value = true
  try {
    await updateRolePermissions(currentRole.value.id, selectedPerms.value)
    ElMessage.success('权限已更新')
    permDialog.value = false
  } catch (e: any) {
    if (e?.message) ElMessage.error(e.message)
  } finally {
    saving.value = false
  }
}

function handleAdd() {
  isEdit.value = false
  Object.assign(form, { id: 0, role_code: '', role_name: '', description: '', level: 0 })
  formDialog.value = true
}

function handleEdit(row: Role) {
  isEdit.value = true
  Object.assign(form, {
    id: row.id,
    role_code: row.role_code,
    role_name: row.role_name,
    description: row.description || '',
    level: row.level ?? 0,
  })
  formDialog.value = true
}

async function handleSave() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    saving.value = true
    if (isEdit.value) {
      await updateRole(form.id, {
        role_name: form.role_name.trim(),
        description: form.description,
        level: form.level,
      })
      ElMessage.success('角色已更新')
    } else {
      await createRole({
        role_code: form.role_code.trim(),
        role_name: form.role_name.trim(),
        description: form.description || undefined,
        level: form.level,
      })
      ElMessage.success('角色创建成功')
    }
    formDialog.value = false
    loadData()
  } catch (e: any) {
    if (e?.message) ElMessage.error(e.message)
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: Role) {
  try {
    await ElMessageBox.confirm(
      `确定删除角色【${row.role_name}】吗？该角色仍有 ${row.user_count ?? 0} 个在用账号时不可删除。`,
      '提示',
      { type: 'warning' },
    )
    await deleteRole(row.id)
    ElMessage.success('角色已删除')
    loadData()
  } catch (e: any) {
    if (e?.message) ElMessage.error(e.message)
  }
}

onMounted(loadData)
</script>
