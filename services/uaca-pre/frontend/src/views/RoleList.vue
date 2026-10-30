<template>
  <div class="page-card">
    <h2 class="mb-md">角色管理</h2>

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
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="handleEditPerms(row)">配置权限</el-button>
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
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { listRoles, getRole, updateRolePermissions, listPermissions, type Role, type PermissionItem } from '@/api/role'

const loading = ref(false)
const tableData = ref<Role[]>([])
const permDialog = ref(false)
const saving = ref(false)
const currentRole = ref<Role | null>(null)
const selectedPerms = ref<string[]>([])
const allPerms = ref<PermissionItem[]>([])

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
  selectedPerms.value = (detail.permissions || []).map((p) => p.perm_code)
  permDialog.value = true
}

async function handleSavePerms() {
  if (!currentRole.value) return
  saving.value = true
  try {
    await updateRolePermissions(currentRole.value.id, selectedPerms.value)
    ElMessage.success('权限已更新')
    permDialog.value = false
  } finally {
    saving.value = false
  }
}

onMounted(loadData)
</script>
