<template>
  <div class="dict-management">
    <el-row :gutter="16">
      <!-- 字典分组列表 -->
      <el-col :span="6">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>字典分组</span>
              <el-button type="primary" size="small" :icon="Plus" @click="openCreate">新建</el-button>
            </div>
          </template>
          <el-menu :default-active="activeDictCode" class="dict-menu" @select="onSelectDict">
            <el-menu-item v-for="g in dictGroups" :key="g.dict_code" :index="g.dict_code">
              <span>{{ g.dict_code }}</span>
              <el-tag size="small" round>{{ g.item_count }}</el-tag>
            </el-menu-item>
          </el-menu>
        </el-card>
      </el-col>

      <!-- 字典项列表 -->
      <el-col :span="18">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>字典项 - {{ activeDictCode }}</span>
              <el-button type="primary" size="small" :icon="Plus" @click="openCreate">新增项</el-button>
            </div>
          </template>
          <el-table :data="dictItems" stripe v-loading="loading" size="small">
            <el-table-column prop="sort_order" label="排序" width="60" align="center" />
            <el-table-column prop="dict_value" label="字典值" width="100" />
            <el-table-column prop="dict_label" label="标签" min-width="140" />
            <el-table-column prop="parent_code" label="父编码" width="100" />
            <el-table-column prop="remark" label="备注" min-width="120" show-overflow-tooltip />
            <el-table-column prop="is_active" label="状态" width="70" align="center">
              <template #default="{ row }">
                <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
                  {{ row.is_active ? '启用' : '停用' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="120" fixed="right">
              <template #default="{ row }">
                <el-button size="small" link @click="openEdit(row)">编辑</el-button>
                <el-button size="small" link type="danger" @click="handleDelete(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>

    <!-- 新建/编辑对话框 -->
    <el-dialog v-model="showCreateDialog" :title="editTarget ? '编辑字典项' : '新建字典项'" width="480px">
      <el-form :model="form" label-width="80px" ref="formRef" :rules="rules">
        <el-form-item label="字典编码" v-if="!editTarget">
          <el-input v-model="form.dict_code" placeholder="如：title" />
        </el-form-item>
        <el-form-item label="字典值" prop="dict_value">
          <el-input v-model="form.dict_value" placeholder="唯一值" />
        </el-form-item>
        <el-form-item label="字典标签" prop="dict_label">
          <el-input v-model="form.dict_label" placeholder="显示标签" />
        </el-form-item>
        <el-form-item label="父编码">
          <el-input v-model="form.parent_code" placeholder="层级父编码" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort_order" :min="0" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="submitForm" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  listDictGroups,
  listDictItems,
  createDictItem,
  updateDictItem,
  deleteDictItem,
  type DictItem,
  type DictGroup,
} from '@/api/dict'

const dictGroups = ref<DictGroup[]>([])
const dictItems = ref<DictItem[]>([])
const activeDictCode = ref('')
const loading = ref(false)
const showCreateDialog = ref(false)
const editTarget = ref<DictItem | null>(null)
const submitting = ref(false)
const formRef = ref<FormInstance>()

const form = ref<Partial<DictItem>>({
  dict_value: '',
  dict_label: '',
  parent_code: '',
  sort_order: 0,
  remark: '',
  is_active: 1,
})

const rules = {
  dict_value: [{ required: true, message: '请输入字典值', trigger: 'blur' }],
  dict_label: [{ required: true, message: '请输入标签', trigger: 'blur' }],
}

async function loadGroups() {
  try {
    dictGroups.value = await listDictGroups()
    if (dictGroups.value.length > 0 && !activeDictCode.value) {
      activeDictCode.value = dictGroups.value[0].dict_code
      await loadItems()
    }
  } catch {
    // 非阻塞
  }
}

async function loadItems() {
  if (!activeDictCode.value) return
  loading.value = true
  try {
    dictItems.value = await listDictItems(activeDictCode.value)
  } finally {
    loading.value = false
  }
}

function onSelectDict(code: string) {
  activeDictCode.value = code
  loadItems()
}

function openEdit(item: DictItem) {
  editTarget.value = item
  form.value = { ...item }
  showCreateDialog.value = true
}

function openCreate() {
  editTarget.value = null
  form.value = {
    dict_code: activeDictCode.value,
    dict_value: '',
    dict_label: '',
    parent_code: '',
    sort_order: 0,
    remark: '',
    is_active: 1,
  }
  showCreateDialog.value = true
}

async function submitForm() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid: boolean) => {
    if (!valid) return
    submitting.value = true
    try {
      if (editTarget.value) {
        await updateDictItem(editTarget.value.id, form.value)
        ElMessage.success('更新成功')
      } else {
        await createDictItem(form.value)
        ElMessage.success('创建成功')
      }
      showCreateDialog.value = false
      await loadItems()
      await loadGroups()
    } finally {
      submitting.value = false
    }
  })
}

async function handleDelete(row: DictItem) {
  await ElMessageBox.confirm(`确定删除字典项「${row.dict_label}」？`, '确认删除', { type: 'warning' })
  await deleteDictItem(row.id)
  ElMessage.success('已删除')
  await loadItems()
  await loadGroups()
}

watch(activeDictCode, () => {
  editTarget.value = null
})

onMounted(loadGroups)
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.dict-menu {
  border-right: none;
}
.dict-menu .el-menu-item {
  justify-content: space-between;
}
</style>
