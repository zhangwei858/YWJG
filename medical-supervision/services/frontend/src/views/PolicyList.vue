<template>
  <div class="policy-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>制度文档库</span>
          <div>
            <el-button type="primary" :icon="Plus" @click="openCreate">发布制度</el-button>
            <el-button :icon="Refresh" @click="loadList">刷新</el-button>
          </div>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="分类">
          <el-select v-model="filter.category" placeholder="全部" clearable style="width: 180px">
            <el-option label="医疗质量" value="medical_quality" />
            <el-option label="安全管理" value="safety_management" />
            <el-option label="感染控制" value="infection_control" />
            <el-option label="药事管理" value="pharmacy" />
            <el-option label="护理管理" value="nursing" />
            <el-option label="其他" value="other" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filter.is_active" placeholder="全部" clearable style="width: 120px">
            <el-option label="生效中" :value="1" />
            <el-option label="已废止" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filter.keyword" placeholder="标题/编号" clearable style="width: 200px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="doc_code" label="编号" width="160" />
        <el-table-column prop="title" label="标题" min-width="220">
          <template #default="{ row }">
            <el-button link type="primary" @click="viewDetail(row.id)">{{ row.title }}</el-button>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="分类" width="120">
          <template #default="{ row }">
            <el-tag size="small">{{ categoryMap[row.category] || row.category }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="version" label="版本" width="80" />
        <el-table-column prop="publish_date" label="发布日期" width="120" />
        <el-table-column prop="expire_date" label="过期日期" width="120" />
        <el-table-column prop="is_active" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '生效中' : '已废止' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="publisher_name" label="发布人" width="100" />
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewDetail(row.id)">详情</el-button>
            <el-button size="small" type="primary" link @click="openEdit(row)">编辑</el-button>
            <el-button v-if="row.is_active" size="small" type="warning" link @click="onRevoke(row)">撤回</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        class="mt-4"
        v-model:current-page="filter.page"
        v-model:page-size="filter.page_size"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadList"
        @current-change="loadList"
      />
    </el-card>

    <!-- 详情对话框 -->
    <el-dialog v-model="detailVisible" title="制度详情" width="800px">
      <el-descriptions :column="2" border v-if="detail">
        <el-descriptions-item label="编号">{{ detail.doc_code }}</el-descriptions-item>
        <el-descriptions-item label="版本">{{ detail.version }}</el-descriptions-item>
        <el-descriptions-item label="分类">{{ categoryMap[detail.category] || detail.category }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="detail.is_active ? 'success' : 'info'" size="small">{{ detail.is_active ? '生效中' : '已废止' }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="标题" :span="2">{{ detail.title }}</el-descriptions-item>
        <el-descriptions-item label="发布人">{{ detail.publisher_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="发布日期">{{ detail.publish_date || '-' }}</el-descriptions-item>
        <el-descriptions-item label="过期日期" :span="2">{{ detail.expire_date || '-' }}</el-descriptions-item>
        <el-descriptions-item label="附件路径" :span="2">{{ detail.file_path || '-' }}</el-descriptions-item>
      </el-descriptions>
      <el-divider content-position="left">制度内容</el-divider>
      <div class="policy-content">{{ detail?.content || '（无内容）' }}</div>
    </el-dialog>

    <!-- 创建/编辑对话框 -->
    <el-dialog v-model="formVisible" :title="editingId ? '编辑制度' : '发布制度'" width="720px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="编号" prop="doc_code">
          <el-input v-model="form.doc_code" :disabled="!!editingId" maxlength="32" />
        </el-form-item>
        <el-form-item label="分类" prop="category">
          <el-select v-model="form.category" style="width: 240px">
            <el-option label="医疗质量" value="medical_quality" />
            <el-option label="安全管理" value="safety_management" />
            <el-option label="感染控制" value="infection_control" />
            <el-option label="药事管理" value="pharmacy" />
            <el-option label="护理管理" value="nursing" />
            <el-option label="其他" value="other" />
          </el-select>
        </el-form-item>
        <el-form-item label="标题" prop="title">
          <el-input v-model="form.title" maxlength="256" />
        </el-form-item>
        <el-form-item label="版本">
          <el-input v-model="form.version" maxlength="16" style="width: 200px" />
        </el-form-item>
        <el-form-item label="发布日期">
          <el-date-picker v-model="form.publish_date" type="date" value-format="YYYY-MM-DD" style="width: 200px" />
        </el-form-item>
        <el-form-item label="过期日期">
          <el-date-picker v-model="form.expire_date" type="date" value-format="YYYY-MM-DD" style="width: 200px" />
        </el-form-item>
        <el-form-item label="附件路径">
          <el-input v-model="form.file_path" maxlength="256" placeholder="如：/files/policy/xxx.pdf" />
        </el-form-item>
        <el-form-item label="制度内容">
          <el-input v-model="form.content" type="textarea" :rows="8" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import {
  getPolicies, getPolicy, createPolicy, updatePolicy, revokePolicy,
  type Policy, type PolicyDetail,
} from '@/api/policy'

const categoryMap: Record<string, string> = {
  medical_quality: '医疗质量',
  safety_management: '安全管理',
  infection_control: '感染控制',
  pharmacy: '药事管理',
  nursing: '护理管理',
  other: '其他',
}

const list = ref<Policy[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1, page_size: 10,
  category: '', is_active: undefined as number | undefined, keyword: '',
})

const detailVisible = ref(false)
const detail = ref<PolicyDetail | null>(null)

const formVisible = ref(false)
const editingId = ref<number | null>(null)
const submitting = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({
  doc_code: '', category: 'medical_quality', title: '', version: '1.0',
  content: '', file_path: '', publish_date: '', expire_date: '',
})
const rules = {
  doc_code: [{ required: true, message: '请输入编号', trigger: 'blur' }],
  category: [{ required: true, message: '请选择分类', trigger: 'change' }],
  title: [{ required: true, message: '请输入标题', trigger: 'blur' }],
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getPolicies({
      page: filter.page, page_size: filter.page_size,
      category: filter.category || undefined,
      is_active: filter.is_active, keyword: filter.keyword || undefined,
    })
    list.value = res?.items || []
    total.value = res?.total || 0
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

function onSearch() { filter.page = 1; loadList() }
function onReset() {
  filter.category = ''
  filter.is_active = undefined
  filter.keyword = ''
  filter.page = 1
  loadList()
}

async function viewDetail(id: number) {
  try {
    const res: any = await getPolicy(id)
    detail.value = res
    detailVisible.value = true
  } catch (e: any) {
    ElMessage.error(e.message || '加载详情失败')
  }
}

function openCreate() {
  editingId.value = null
  form.doc_code = ''
  form.category = 'medical_quality'
  form.title = ''
  form.version = '1.0'
  form.content = ''
  form.file_path = ''
  form.publish_date = ''
  form.expire_date = ''
  formVisible.value = true
}

async function openEdit(row: Policy) {
  try {
    const res: any = await getPolicy(row.id)
    const d = res
    editingId.value = row.id
    form.doc_code = d.doc_code
    form.category = d.category
    form.title = d.title
    form.version = d.version
    form.content = d.content
    form.file_path = d.file_path
    form.publish_date = d.publish_date || ''
    form.expire_date = d.expire_date || ''
    formVisible.value = true
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  }
}

async function submitForm() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      const payload = {
        doc_code: form.doc_code,
        category: form.category,
        title: form.title,
        version: form.version || '1.0',
        content: form.content || undefined,
        file_path: form.file_path || undefined,
        publish_date: form.publish_date || undefined,
        expire_date: form.expire_date || undefined,
      }
      if (editingId.value) {
        await updatePolicy(editingId.value, payload)
        ElMessage.success('制度已更新')
      } else {
        await createPolicy(payload)
        ElMessage.success('制度已发布')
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

async function onRevoke(row: Policy) {
  try {
    await ElMessageBox.confirm(`确认撤回制度 "${row.title}"？撤回后将不可恢复。`, '确认', { type: 'warning' })
    await revokePolicy(row.id)
    ElMessage.success('已撤回')
    loadList()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e.message || '撤回失败')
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
.policy-content {
  white-space: pre-wrap;
  line-height: 1.8;
  padding: 12px;
  background: #fafafa;
  border-radius: 4px;
  min-height: 120px;
  max-height: 400px;
  overflow-y: auto;
}
</style>
