<template>
  <div class="physician-assessment">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>医师考核管理</span>
          <el-button type="primary" :icon="Plus" @click="openCreate">新增考核</el-button>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="医师">
          <el-select
            v-model="filter.physician_id"
            placeholder="选择医师"
            clearable
            filterable
            style="width:180px"
            @change="onPhysicianChange"
          >
            <el-option v-for="p in physicians" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="filter.assessment_type" placeholder="全部类型" clearable style="width:130px">
            <el-option label="年度考核" value="annual" />
            <el-option label="轮转考核" value="rotation" />
            <el-option label="日常考核" value="daily" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="physician_name" label="医师姓名" width="120" />
        <el-table-column prop="assessment_type_name" label="考核类型" width="100">
          <template #default="{ row }">
            <el-tag :type="typeTagType(row.assessment_type)" size="small">{{ row.assessment_type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="assessment_period" label="考核周期" width="120" />
        <el-table-column prop="overall_score" label="综合得分" width="100" align="center">
          <template #default="{ row }">
            <span :class="scoreClass(row.overall_score)">{{ row.overall_score ?? '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="assessment_result" label="考核结果" width="100">
          <template #default="{ row }">
            <el-tag :type="resultTagType(row.assessment_result)" size="small">{{ row.assessment_result }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="comment" label="评语" min-width="180" show-overflow-tooltip />
        <el-table-column prop="created_by_name" label="记录人" width="100" />
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewDetail(row)">详情</el-button>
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

    <!-- 新增考核弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="`新增${typeLabel(form.assessment_type)}记录`"
      width="680px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="医师" prop="physician_id">
          <el-select v-model="form.physician_id" placeholder="请选择医师" filterable style="width:100%">
            <el-option v-for="p in physicians" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="考核类型" prop="assessment_type">
          <el-radio-group v-model="form.assessment_type">
            <el-radio value="annual">年度考核</el-radio>
            <el-radio value="rotation">轮转考核</el-radio>
            <el-radio value="daily">日常考核</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="考核周期" prop="assessment_period">
          <el-input v-model="form.assessment_period" placeholder="如：2025-Q1" />
        </el-form-item>
        <el-divider content-position="left">评分项（满分100）</el-divider>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="临床技能" prop="clinical_skills">
              <el-input-number v-model="form.clinical_skills" :min="0" :max="100" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="医疗质量" prop="medical_quality">
              <el-input-number v-model="form.medical_quality" :min="0" :max="100" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="教学评分" prop="teaching_score">
              <el-input-number v-model="form.teaching_score" :min="0" :max="100" style="width:100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="科研评分" prop="research_score">
              <el-input-number v-model="form.research_score" :min="0" :max="100" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="医德评分" prop="ethics_score">
              <el-input-number v-model="form.ethics_score" :min="0" :max="100" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="综合得分" prop="overall_score">
              <el-input-number v-model="form.overall_score" :min="0" :max="100" style="width:100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="考核结果">
          <el-radio-group v-model="form.assessment_result">
            <el-radio value="合格">合格</el-radio>
            <el-radio value="不合格">不合格</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="评语">
          <el-input v-model="form.comment" type="textarea" :rows="3" placeholder="可选填写评语" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="onSubmit">确定</el-button>
      </template>
    </el-dialog>

    <!-- 详情弹窗 -->
    <el-dialog v-model="detailVisible" title="考核详情" width="560px" destroy-on-close>
      <el-descriptions v-if="detail" :column="2" border>
        <el-descriptions-item label="医师姓名">{{ detail.physician_name }}</el-descriptions-item>
        <el-descriptions-item label="考核类型">{{ detail.assessment_type_name }}</el-descriptions-item>
        <el-descriptions-item label="考核周期">{{ detail.assessment_period }}</el-descriptions-item>
        <el-descriptions-item label="综合得分">{{ detail.overall_score ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="临床技能">{{ detail.clinical_skills ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="医疗质量">{{ detail.medical_quality ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="教学评分">{{ detail.teaching_score ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="科研评分">{{ detail.research_score ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="医德评分">{{ detail.ethics_score ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="考核结果">
          <el-tag :type="resultTagType(detail.assessment_result)" size="small">{{ detail.assessment_result }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item v-if="detail.comment" label="评语" :span="2">{{ detail.comment }}</el-descriptions-item>
        <el-descriptions-item label="记录人">{{ detail.created_by_name }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ detail.created_at }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  getAssessments,
  createAssessment,
  getAssessment,
  type Assessment,
  type AssessmentCreateData,
} from '@/api/assessment'
import { listPhysicians } from '@/api/physician'

const list = ref<Assessment[]>([])
const physicians = ref<{ id: number; name: string }[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1,
  page_size: 10,
  physician_id: undefined as number | undefined,
  assessment_type: undefined as string | undefined,
})

const dialogVisible = ref(false)
const submitting = ref(false)
const formRef = ref<FormInstance>()
const form = reactive<AssessmentCreateData>({
  physician_id: 0,
  assessment_type: 'annual',
  assessment_period: '',
  assessment_result: '合格',
})
const rules: FormRules = {
  physician_id: [{ required: true, message: '请选择医师', trigger: 'change' }],
  assessment_type: [{ required: true, message: '请选择考核类型', trigger: 'change' }],
  assessment_period: [{ required: true, message: '请填写考核周期', trigger: 'blur' }],
}

const detailVisible = ref(false)
const detail = ref<Assessment | null>(null)

const typeMap: Record<string, string> = { annual: '年度考核', rotation: '轮转考核', daily: '日常考核' }
const typeTagMap: Record<string, string> = { annual: 'primary', rotation: 'success', daily: 'warning' }
function typeLabel(t: string) { return typeMap[t] || t }
function typeTagType(t: string) { return typeTagMap[t] || 'info' }
function resultTagType(r: string) { return r === '合格' ? 'success' : 'danger' }
function scoreClass(score: number | null) {
  if (score === null) return ''
  if (score >= 90) return 'score-excellent'
  if (score >= 75) return 'score-good'
  if (score >= 60) return 'score-pass'
  return 'score-fail'
}

async function loadPhysicians() {
  try {
    const res: any = await listPhysicians({ page: 1, page_size: 500 })
    physicians.value = res?.items || []
  } catch {
    physicians.value = []
  }
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getAssessments({
      page: filter.page,
      page_size: filter.page_size,
      physician_id: filter.physician_id,
      assessment_type: filter.assessment_type,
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
  filter.physician_id = undefined
  filter.assessment_type = undefined
  filter.page = 1
  loadList()
}

function onPhysicianChange() {
  filter.physician_id = filter.physician_id
  onSearch()
}

function openCreate() {
  form.physician_id = filter.physician_id || 0
  form.assessment_type = 'annual'
  form.assessment_period = ''
  form.clinical_skills = undefined
  form.medical_quality = undefined
  form.teaching_score = undefined
  form.research_score = undefined
  form.ethics_score = undefined
  form.overall_score = undefined
  form.assessment_result = '合格'
  form.comment = ''
  dialogVisible.value = true
}

async function onSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    if (form.physician_id === 0) {
      ElMessage.warning('请选择医师')
      return
    }
    submitting.value = true
    try {
      await createAssessment(form)
      ElMessage.success('考核记录创建成功')
      dialogVisible.value = false
      loadList()
    } catch (e: any) {
      ElMessage.error(e.message || '创建失败')
    } finally {
      submitting.value = false
    }
  })
}

async function viewDetail(row: Assessment) {
  try {
    const res: any = await getAssessment(row.id)
    detail.value = res
    detailVisible.value = true
  } catch (e: any) {
    ElMessage.error(e.message || '加载详情失败')
  }
}

onMounted(() => {
  loadPhysicians()
  loadList()
})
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
.score-excellent { color: #67c23a; font-weight: bold; }
.score-good     { color: #409eff; font-weight: bold; }
.score-pass     { color: #e6a23c; }
.score-fail     { color: #f56c6c; font-weight: bold; }
</style>
