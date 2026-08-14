<template>
  <div class="system-config">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>系统配置</span>
        </div>
      </template>
      <el-tabs v-model="activeTab">
        <el-tab-pane label="全部" name="all" />
        <el-tab-pane label="系统" name="system" />
        <el-tab-pane label="通知" name="notification" />
        <el-tab-pane label="安全" name="security" />
      </el-tabs>

      <el-table :data="filteredConfigs" stripe v-loading="loading" size="small">
        <el-table-column prop="config_key" label="配置键" width="260" />
        <el-table-column prop="category" label="类别" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="categoryTagType(row.category)">{{ row.category }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="配置值" min-width="200">
          <template #default="{ row }">
            <el-input v-if="editingKey === row.config_key" v-model="editValue" size="small" @keydown.enter="saveConfig(row)" @keydown.esc="cancelEdit">
              <template #append>
                <el-button size="small" @click="saveConfig(row)">保存</el-button>
              </template>
            </el-input>
            <span v-else>{{ row.config_value }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="说明" min-width="160" show-overflow-tooltip />
        <el-table-column label="操作" width="80" align="center">
          <template #default="{ row }">
            <el-button v-if="editingKey !== row.config_key" size="small" link @click="startEdit(row)">编辑</el-button>
            <span v-else class="text-secondary">编辑中...</span>
          </template>
        </el-table-column>
        <el-table-column prop="updater_name" label="最后更新" width="120" />
        <el-table-column prop="updated_at" label="更新时间" width="160" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { listConfigs, updateConfig, type SysConfig } from '@/api/system'

const configs = ref<SysConfig[]>([])
const activeTab = ref('all')
const loading = ref(false)
const editingKey = ref<string>('')
const editValue = ref('')

const filteredConfigs = computed(() => {
  if (activeTab.value === 'all') return configs.value
  return configs.value.filter(c => c.category === activeTab.value)
})

function categoryTagType(cat: string) {
  const map: Record<string, string> = { system: '', notification: 'warning', security: 'danger' }
  return map[cat] || 'info'
}

function startEdit(row: SysConfig) {
  editingKey.value = row.config_key
  editValue.value = row.config_value
}

function cancelEdit() {
  editingKey.value = ''
  editValue.value = ''
}

async function saveConfig(row: SysConfig) {
  try {
    await updateConfig(row.config_key, editValue.value)
    ElMessage.success('保存成功')
    editingKey.value = ''
    await loadConfigs()
  } catch {
    // 错误已由拦截器处理
  }
}

async function loadConfigs() {
  loading.value = true
  try {
    configs.value = await listConfigs()
  } finally {
    loading.value = false
  }
}

onMounted(loadConfigs)
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.text-secondary {
  color: var(--text-secondary);
  font-size: 12px;
}
</style>
