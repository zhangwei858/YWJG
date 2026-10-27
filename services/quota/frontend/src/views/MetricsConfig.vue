<template>
  <div class="metrics-config-page">
    <!-- Tab 切换 -->
    <el-tabs v-model="activeCategory" @change="handleCategoryChange" class="mb-md">
      <el-tab-pane
        v-for="cat in CATEGORIES" :key="cat.value"
        :label="`${cat.label} (${categoryCounts[cat.value] ?? 0})`"
        :name="cat.value"
      />
    </el-tabs>

    <!-- 工具栏 -->
    <el-card shadow="never" class="toolbar">
      <div class="toolbar-right">
        <el-button type="primary" @click="handleAdd">
          <el-icon><Plus /></el-icon> 新增指标
        </el-button>
      </div>
    </el-card>

    <!-- 表格 -->
    <el-card shadow="never">
      <el-table v-loading="loading" :data="tableData" stripe border size="small" empty-text="暂无指标数据">
        <el-table-column type="index" label="序号" width="50" :index="(idx: number) => (page - 1) * pageSize + idx + 1" />
        <el-table-column prop="metric_code" label="编码" width="120">
          <template #default="{ row }">
            <el-tag size="small" type="info" effect="plain">{{ row.metric_code }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="metric_name" label="指标名称" min-width="160" show-overflow-tooltip />
        <el-table-column prop="category_name" label="分类" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="categoryTagType(row.category)" size="small">{{ row.category_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="unit" label="单位" width="70" align="center" />
        <el-table-column prop="target_value" label="目标值" width="90" align="right">
          <template #default="{ row }">{{ row.target_value ?? '-' }}</template>
        </el-table-column>
        <el-table-column prop="is_active" label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
              {{ row.is_active ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="handleEdit(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="handleToggleActive(row)">
              {{ row.is_active ? '禁用' : '启用' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="total > 0"
        style="margin-top:12px;justify-content:flex-end"
        layout="total, sizes, prev, pager, next"
        :total="total"
        :current-page="page"
        :page-size="pageSize"
        :page-sizes="[10, 20, 50]"
        @current-change="handlePageChange"
        @size-change="handleSizeChange"
      />
    </el-card>

    <!-- 新增/编辑弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="520px"
      destroy-on-close
      @close="resetForm"
    >
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="80px">
        <el-form-item label="指标编码" prop="metric_code" :rules="isEdit ? [] : formRules.metric_code">
          <el-input v-model="form.metric_code" :disabled="isEdit" placeholder="唯一编码，如 bed_turnover_rate" />
        </el-form-item>
        <el-form-item label="指标名称" prop="metric_name">
          <el-input v-model="form.metric_name" placeholder="如：床位周转率" />
        </el-form-item>
        <el-form-item label="分类" prop="category">
          <el-select v-model="form.category" placeholder="选择分类" style="width:100%">
            <el-option v-for="cat in CATEGORIES" :key="cat.value" :label="cat.label" :value="cat.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="单位" prop="unit">
          <el-input v-model="form.unit" placeholder="如：%、次、天" />
        </el-form-item>
        <el-form-item label="导向" prop="direction">
          <el-select v-model="form.direction" placeholder="选择导向" style="width:100%">
            <el-option label="越高越好" value="越高越好" />
            <el-option label="越低越好" value="越低越好" />
            <el-option label="适中" value="适中" />
          </el-select>
        </el-form-item>
        <el-form-item label="数据来源">
          <el-input v-model="form.data_source" placeholder="如：HIS系统、HRP系统" />
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="可选" />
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
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  listMetricConfigs,
  createMetricConfig,
  updateMetricConfig,
  type MetricConfig,
  type MetricCreateReq,
  type MetricUpdateReq,
} from '@/api/metrics'

const CATEGORIES = [
  { value: '效率', label: '效率' },
  { value: '质量', label: '质量' },
  { value: '安全', label: '安全' },
  { value: '药事', label: '药事' },
  { value: '护理', label: '护理' },
  { value: '服务', label: '服务' },
]

const activeCategory = ref('')
const loading = ref(false)
const tableData = ref<MetricConfig[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const categoryCounts = ref<Record<string, number>>({})

// 弹窗
const dialogVisible = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const formRef = ref()
const form = reactive<Omit<MetricCreateReq, 'metric_code'> & { metric_code: string }>({
  metric_code: '',
  metric_name: '',
  category: '',
  unit: '',
  direction: '',
  description: '',
  data_source: '',
})

const formRules = {
  metric_code: [{ required: true, message: '请输入指标编码', trigger: 'blur' }],
  metric_name: [{ required: true, message: '请输入指标名称', trigger: 'blur' }],
  category: [{ required: true, message: '请选择分类', trigger: 'change' }],
  unit: [{ required: true, message: '请输入单位', trigger: 'blur' }],
  direction: [{ required: true, message: '请选择导向', trigger: 'change' }],
}

const dialogTitle = ref('')

function categoryTagType(cat: string) {
  const map: Record<string, string> = {
    效率: 'primary', 质量: 'success', 安全: 'danger',
    药事: 'warning', 护理: 'info', 服务: '',
  }
  return map[cat] || ''
}

async function loadData() {
  loading.value = true
  try {
    const params: Record<string, any> = { page: page.value, page_size: pageSize.value }
    if (activeCategory.value) params.category = activeCategory.value
    const res = await listMetricConfigs(params)
    tableData.value = res || []
    total.value = res?.length ?? 0
  } finally {
    loading.value = false
  }
}

async function loadCategoryCounts() {
  try {
    const res = await listMetricConfigs()
    const counts: Record<string, number> = {}
    ;(res as MetricConfig[] | undefined)?.forEach((m) => {
      counts[m.category] = (counts[m.category] ?? 0) + 1
    })
    categoryCounts.value = counts
  } catch { /* ignore */ }
}

function handleCategoryChange() {
  page.value = 1
  loadData()
}

function handleAdd() {
  isEdit.value = false
  dialogTitle.value = '新增指标'
  dialogVisible.value = true
}

function handleEdit(row: MetricConfig) {
  isEdit.value = true
  dialogTitle.value = '编辑指标'
  // 三项都从列表 DTO 回填：以前 direction/description 恒置空，弹窗里看不到已配置的导向与说明
  Object.assign(form, {
    metric_code: row.metric_code,
    metric_name: row.metric_name,
    category: row.category,
    unit: row.unit,
    direction: row.direction || '',
    description: row.definition || '',
    data_source: row.data_source || '',
  })
  dialogVisible.value = true
}

async function handleToggleActive(row: MetricConfig) {
  const newActive = row.is_active ? 0 : 1
  await updateMetricConfig(row.metric_code, { is_active: newActive })
  ElMessage.success(newActive ? '已启用' : '已禁用')
  await Promise.all([loadData(), loadCategoryCounts()])
}

async function handleSubmit() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
  } catch { return }
  submitting.value = true
  try {
    if (isEdit.value) {
      const updateReq: MetricUpdateReq = {
        metric_name: form.metric_name || undefined,
        category: form.category || undefined,
        unit: form.unit || undefined,
        direction: form.direction || undefined,
        description: form.description || undefined,
        data_source: form.data_source || undefined,
      }
      await updateMetricConfig(form.metric_code, updateReq)
      ElMessage.success('更新成功')
    } else {
      await createMetricConfig({
        metric_code: form.metric_code,
        metric_name: form.metric_name,
        category: form.category,
        unit: form.unit,
        direction: form.direction,
        description: form.description || undefined,
        data_source: form.data_source || undefined,
      })
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await Promise.all([loadData(), loadCategoryCounts()])
  } finally {
    submitting.value = false
  }
}

function resetForm() {
  form.metric_code = ''
  form.metric_name = ''
  form.category = ''
  form.unit = ''
  form.direction = ''
  form.description = ''
  form.data_source = ''
}

function handlePageChange(p: number) { page.value = p; loadData() }
function handleSizeChange(s: number) { pageSize.value = s; page.value = 1; loadData() }

onMounted(async () => {
  await Promise.all([loadData(), loadCategoryCounts()])
})
</script>

<style scoped>
.mb-md { margin-bottom: 16px; }
.toolbar { margin-bottom: 12px; }
.toolbar-right { display: flex; justify-content: flex-end; }
</style>
