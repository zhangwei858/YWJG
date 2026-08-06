<template>
  <div class="page-card">
    <div class="flex-between mb-md">
      <h2>科室管理</h2>
      <el-button
        v-if="auth.hasPerm('department:create')"
        type="primary"
        :icon="Plus"
        @click="handleAdd(null)"
      >新建根科室</el-button>
    </div>

    <el-table
      :data="treeData"
      v-loading="loading"
      row-key="id"
      :tree-props="{ children: 'children' }"
      default-expand-all
      border
    >
      <el-table-column prop="dept_name" label="科室名称" min-width="200" />
      <el-table-column prop="dept_code" label="代码" width="120" />
      <el-table-column prop="category" label="类型" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="row.category === 'clinical' ? 'success' : 'warning'" size="small">
            {{ row.category === 'clinical' ? '临床' : '行政' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="sort_order" label="排序" width="80" align="center" />
      <el-table-column label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="row.status === 1 ? 'success' : 'info'" size="small">
            {{ row.status === 1 ? '启用' : '禁用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="handleAdd(row)">新增子科室</el-button>
          <el-button link type="primary" size="small" @click="handleEdit(row)">编辑</el-button>
          <el-button
            v-if="auth.hasPerm('department:delete')"
            link
            type="danger"
            size="small"
            @click="handleDelete(row)"
          >删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 编辑弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="500px"
      @close="resetForm"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="父科室">
          <el-input :model-value="form.parent_id ? parentName : '（根科室）'" disabled />
        </el-form-item>
        <el-form-item label="代码" prop="dept_code">
          <el-input v-model="form.dept_code" :disabled="isEdit" />
        </el-form-item>
        <el-form-item label="名称" prop="dept_name">
          <el-input v-model="form.dept_name" />
        </el-form-item>
        <el-form-item label="类型">
          <el-radio-group v-model="form.category">
            <el-radio label="clinical">临床</el-radio>
            <el-radio label="admin">行政</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort_order" :min="0" :max="999" />
        </el-form-item>
        <el-form-item label="联系人">
          <el-input v-model="form.contact_person" />
        </el-form-item>
        <el-form-item label="联系电话">
          <el-input v-model="form.contact_phone" />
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
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import {
  listDepartmentsTree,
  createDepartment,
  updateDepartment,
  deleteDepartment,
  type DepartmentTreeNode,
} from '@/api/department'

const auth = useAuthStore()

const loading = ref(false)
const treeData = ref<DepartmentTreeNode[]>([])

const dialogVisible = ref(false)
const saving = ref(false)
const formRef = ref<FormInstance>()
const isEdit = ref(false)
const parentName = ref('')

const form = reactive({
  id: 0,
  dept_code: '',
  dept_name: '',
  parent_id: null as number | null,
  category: 'clinical',
  sort_order: 0,
  contact_person: '',
  contact_phone: '',
  status: 1,
})

const rules: FormRules = {
  dept_code: [{ required: true, message: '请输入科室代码', trigger: 'blur' }],
  dept_name: [{ required: true, message: '请输入科室名称', trigger: 'blur' }],
}

const dialogTitle = computed(() => (isEdit.value ? '编辑科室' : '新建科室'))

async function loadData() {
  loading.value = true
  try {
    treeData.value = await listDepartmentsTree()
  } finally {
    loading.value = false
  }
}

function handleAdd(parent: DepartmentTreeNode | null) {
  isEdit.value = false
  form.id = 0
  form.dept_code = ''
  form.dept_name = ''
  form.parent_id = parent?.id || null
  form.category = 'clinical'
  form.sort_order = 0
  form.contact_person = ''
  form.contact_phone = ''
  form.status = 1
  parentName.value = parent?.dept_name || ''
  dialogVisible.value = true
}

function handleEdit(row: DepartmentTreeNode) {
  isEdit.value = true
  Object.assign(form, {
    id: row.id,
    dept_code: row.dept_code,
    dept_name: row.dept_name,
    parent_id: row.parent_id,
    category: row.category,
    sort_order: row.sort_order,
    contact_person: row.contact_person || '',
    contact_phone: row.contact_phone || '',
    status: row.status,
  })
  parentName.value = ''
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    saving.value = true
    if (isEdit.value) {
      await updateDepartment(form.id, {
        dept_name: form.dept_name,
        parent_id: form.parent_id,
        category: form.category,
        sort_order: form.sort_order,
        contact_person: form.contact_person,
        contact_phone: form.contact_phone,
        status: form.status,
      })
      ElMessage.success('更新成功')
    } else {
      await createDepartment({
        dept_code: form.dept_code,
        dept_name: form.dept_name,
        parent_id: form.parent_id,
        category: form.category,
        sort_order: form.sort_order,
        contact_person: form.contact_person,
        contact_phone: form.contact_phone,
        status: form.status,
      })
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

async function handleDelete(row: DepartmentTreeNode) {
  try {
    await ElMessageBox.confirm(`确定删除科室【${row.dept_name}】吗？`, '提示', { type: 'warning' })
    await deleteDepartment(row.id)
    ElMessage.success('已删除')
    loadData()
  } catch (e) {
    // 取消
  }
}

function resetForm() {
  formRef.value?.resetFields()
}

onMounted(loadData)
</script>
