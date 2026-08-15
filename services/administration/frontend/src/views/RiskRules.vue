<template>
  <div class="risk-rules">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>预警规则配置</span>
          <el-button type="primary" :icon="Plus" @click="openCreate">新增规则</el-button>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="类别">
          <el-select v-model="filter.rule_category" placeholder="全部" clearable style="width:140px">
            <el-option label="质量管理" value="quality" />
            <el-option label="医疗安全" value="safety" />
            <el-option label="合理用药" value="drug" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filter.is_active" placeholder="全部" clearable style="width:100px">
            <el-option label="启用" :value="1" />
            <el-option label="禁用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="rule_code" label="规则编码" width="130" />
        <el-table-column prop="rule_name" label="规则名称" min-width="180" />
        <el-table-column prop="rule_category" label="类别" width="100">
          <template #default="{ row }">
            <el-tag size="small">{{ categoryLabel(row.rule_category) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="alert_level_name" label="预警级别" width="100">
          <template #default="{ row }">
            <el-tag :type="levelTagType(row.alert_level)" size="small">{{ row.alert_level_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="is_active_name" label="状态" width="80">
          <template #default="{ row }">
            <el-switch
              :model-value="row.is_active === 1"
              @change="toggleActive(row)"
            />
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="openEdit(row)">编辑</el-button>
            <el-button size="small" link type="danger" @click="onDelete(row)">删除</el-button>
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

    <!-- 新增/编辑弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑规则' : '新增规则'"
      width="640px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="规则编码" prop="rule_code">
              <el-input v-model="form.rule_code" :disabled="isEdit" placeholder="如: QUALITY_001" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="规则名称" prop="rule_name">
              <el-input v-model="form.rule_name" placeholder="请输入规则名称" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="规则类别" prop="rule_category">
              <el-select v-model="form.rule_category" placeholder="请选择" style="width:100%">
                <el-option label="质量管理" value="quality" />
                <el-option label="医疗安全" value="safety" />
                <el-option label="合理用药" value="drug" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="预警级别" prop="alert_level">
              <el-select v-model="form.alert_level" placeholder="请选择" style="width:100%">
                <el-option label="低" :value="1" />
                <el-option label="中" :value="2" />
                <el-option label="高" :value="3" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="触发条件" prop="trigger_condition">
          <el-input
            v-model="form.triggerConditionStr"
            type="textarea"
            :rows="5"
            placeholder='JSON格式，如：{"threshold":80,"operator":"<"}'
          />
        </el-form-item>
        <el-form-item label="通知角色">
          <el-select v-model="form.notify_roles" multiple placeholder="选择通知角色" style="width:100%">
            <el-option label="管理员" value="admin" />
            <el-option label="科室主任" value="dept_head" />
            <el-option label="医务科" value="medical_affairs" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="onSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  getRiskRules,
  createRiskRule,
  updateRiskRule,
  deleteRiskRule,
  type RiskRule,
  type RiskRuleCreateData,
  type RiskRuleUpdateData,
} from '@/api/risk'

const list = ref<RiskRule[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1,
  page_size: 10,
  rule_category: '' as string | undefined,
  is_active: undefined as number | undefined,
})

const dialogVisible = ref(false)
const isEdit = ref(false)
const editingId = ref<number | null>(null)
const submitting = ref(false)
const formRef = ref<FormInstance>()

const categoryMap: Record<string, string> = {
  quality: '质量管理',
  safety: '医疗安全',
  drug: '合理用药',
}
function categoryLabel(key: string) {
  return categoryMap[key] || key
}
function levelTagType(level: number) {
  return ({ 1: 'info', 2: 'warning', 3: 'danger' } as const)[level] || 'info'
}

const emptyForm = (): RiskRuleCreateData => ({
  rule_code: '',
  rule_name: '',
  rule_category: 'quality',
  trigger_condition: {},
  alert_level: 1,
  notify_roles: ['admin'],
  is_active: 1,
})

const form = reactive<{
  rule_code: string
  rule_name: string
  rule_category: string
  trigger_condition: Record<string, any>
  triggerConditionStr: string
  alert_level: number
  notify_roles: string[]
  is_active: number
}>({
  rule_code: '',
  rule_name: '',
  rule_category: 'quality',
  trigger_condition: {},
  triggerConditionStr: '',
  alert_level: 1,
  notify_roles: ['admin'],
  is_active: 1,
})

const rules: FormRules = {
  rule_code: [{ required: true, message: '请输入规则编码', trigger: 'blur' }],
  rule_name: [{ required: true, message: '请输入规则名称', trigger: 'blur' }],
  rule_category: [{ required: true, message: '请选择规则类别', trigger: 'change' }],
  alert_level: [{ required: true, message: '请选择预警级别', trigger: 'change' }],
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getRiskRules({
      page: filter.page,
      page_size: filter.page_size,
      rule_category: filter.rule_category || undefined,
      is_active: filter.is_active,
    })
    list.value = res?.items || []
    total.value = res?.total || 0
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

function onSearch() {
  filter.page = 1
  loadList()
}

function onReset() {
  filter.rule_category = undefined
  filter.is_active = undefined
  filter.page = 1
  loadList()
}

function openCreate() {
  isEdit.value = false
  editingId.value = null
  Object.assign(form, emptyForm())
  form.triggerConditionStr = '{}'
  dialogVisible.value = true
}

function openEdit(row: RiskRule) {
  isEdit.value = true
  editingId.value = row.id
  form.rule_code = row.rule_code
  form.rule_name = row.rule_name
  form.rule_category = row.rule_category
  form.alert_level = row.alert_level
  form.notify_roles = [...(row.notify_roles || [])]
  form.is_active = row.is_active
  form.trigger_condition = row.trigger_condition || {}
  form.triggerConditionStr = JSON.stringify(row.trigger_condition || {}, null, 2)
  dialogVisible.value = true
}

async function onSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      let parsed: Record<string, any> = {}
      try {
        parsed = JSON.parse(form.triggerConditionStr)
      } catch {
        ElMessage.warning('触发条件格式错误，请使用合法JSON')
        return
      }
      const payload = {
        ...form,
        trigger_condition: parsed,
      }
      if (isEdit.value && editingId.value !== null) {
        const updatePayload: RiskRuleUpdateData = {
          rule_name: payload.rule_name,
          trigger_condition: payload.trigger_condition,
          alert_level: payload.alert_level,
          notify_roles: payload.notify_roles,
          is_active: payload.is_active,
        }
        await updateRiskRule(editingId.value, updatePayload)
        ElMessage.success('规则更新成功')
      } else {
        await createRiskRule(payload as RiskRuleCreateData)
        ElMessage.success('规则创建成功')
      }
      dialogVisible.value = false
      loadList()
    } catch (e: any) {
      ElMessage.error(e.message || '操作失败')
    } finally {
      submitting.value = false
    }
  })
}

async function toggleActive(row: RiskRule) {
  const newStatus = row.is_active === 1 ? 0 : 1
  try {
    await updateRiskRule(row.id, { is_active: newStatus })
    row.is_active = newStatus
    row.is_active_name = newStatus === 1 ? '启用' : '禁用'
    ElMessage.success(newStatus === 1 ? '已启用' : '已禁用')
  } catch (e: any) {
    ElMessage.error(e.message || '操作失败')
  }
}

async function onDelete(row: RiskRule) {
  try {
    await ElMessageBox.confirm(`确定删除规则「${row.rule_name}」？`, '提示', { type: 'warning' })
    await deleteRiskRule(row.id)
    ElMessage.success('删除成功')
    loadList()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e.message || '删除失败')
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
</style>
