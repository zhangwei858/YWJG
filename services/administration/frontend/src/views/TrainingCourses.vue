<template>
  <div class="training-courses">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>培训课程管理</span>
          <el-button type="primary" :icon="Plus" @click="openCreateDialog()">新增课程</el-button>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="课程类型">
          <el-select v-model="filter.course_type" placeholder="全部" clearable style="width: 140px">
            <el-option label="在线" value="在线" />
            <el-option label="线下" value="线下" />
            <el-option label="混合" value="混合" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filter.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="未开始" :value="0" />
            <el-option label="进行中" :value="1" />
            <el-option label="已结束" :value="2" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filter.keyword" placeholder="课程名称" clearable style="width: 200px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadList">查询</el-button>
          <el-button @click="resetFilter">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe border>
        <el-table-column prop="course_code" label="课程编号" width="140" />
        <el-table-column prop="course_name" label="课程名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="course_type" label="类型" width="80">
          <template #default="{ row }">
            <el-tag size="small">{{ row.course_type }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="duration_minutes" label="时长(分)" width="90" />
        <el-table-column prop="status_name" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="question_count" label="题目数" width="80" />
        <el-table-column prop="enrollment_count" label="报名人数" width="80" />
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="openQuestions(row.id)">题库</el-button>
            <el-button size="small" link @click="openEditDialog(row)">编辑</el-button>
            <el-button size="small" link type="danger" @click="handleDelete(row.id)">删除</el-button>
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
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑课程' : '新增课程'" width="600px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="课程编号" prop="course_code">
          <el-input v-model="form.course_code" :disabled="isEdit" placeholder="请输入课程编号" />
        </el-form-item>
        <el-form-item label="课程名称" prop="course_name">
          <el-input v-model="form.course_name" placeholder="请输入课程名称" />
        </el-form-item>
        <el-form-item label="课程类型" prop="course_type">
          <el-select v-model="form.course_type" style="width: 100%">
            <el-option label="在线" value="在线" />
            <el-option label="线下" value="线下" />
            <el-option label="混合" value="混合" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="课程描述" />
        </el-form-item>
        <el-form-item label="时长(分钟)" prop="duration_minutes">
          <el-input-number v-model="form.duration_minutes" :min="1" :max="10080" style="width: 150px" />
        </el-form-item>
        <el-form-item label="难度等级">
          <el-rate v-model="form.difficulty_level" :max="5" />
        </el-form-item>
        <el-form-item label="最大人数">
          <el-input-number v-model="form.max_enrollment" :min="1" :max="10000" style="width: 150px" />
        </el-form-item>
        <el-form-item label="及格分数">
          <el-input-number v-model="form.pass_score" :min="0" :max="100" style="width: 120px" />
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="form.status">
            <el-radio :value="0">未开始</el-radio>
            <el-radio :value="1">进行中</el-radio>
            <el-radio :value="2">已结束</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="开始日期">
          <el-date-picker v-model="form.start_date" type="date" placeholder="选填" style="width: 200px" />
        </el-form-item>
        <el-form-item label="结束日期">
          <el-date-picker v-model="form.end_date" type="date" placeholder="选填" style="width: 200px" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 题目管理弹窗 -->
    <el-dialog v-model="questionDialogVisible" title="题库管理" width="900px" destroy-on-close>
      <div class="question-toolbar">
        <el-button type="primary" size="small" :icon="Plus" @click="openQuestionDialog">添加题目</el-button>
        <span class="ml-auto text-gray-500 text-sm">共 {{ questionTotal }} 题</span>
      </div>
      <el-table :data="questionList" v-loading="questionLoading" stripe border size="small">
        <el-table-column prop="question_text" label="题目" min-width="300" show-overflow-tooltip />
        <el-table-column prop="question_type_name" label="类型" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="qTypeTag(row.question_type)">{{ row.question_type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="difficulty" label="难度" width="80" />
        <el-table-column prop="correct_answer" label="答案" width="100" />
        <el-table-column label="操作" width="120">
          <template #default="{ row }">
            <el-button size="small" link @click="openQuestionDialog(row)">编辑</el-button>
            <el-button size="small" link type="danger" @click="handleDeleteQuestion(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        class="mt-3"
        small
        layout="prev, pager, next"
        :total="questionTotal"
        :page-size="20"
        @current-change="loadQuestions"
      />
    </el-dialog>

    <!-- 题目编辑弹窗 -->
    <el-dialog v-model="questionFormVisible" :title="questionIsEdit ? '编辑题目' : '添加题目'" width="600px" destroy-on-close>
      <el-form ref="qFormRef" :model="questionForm" :rules="qRules" label-width="90px">
        <el-form-item label="题目内容" prop="question_text">
          <el-input v-model="questionForm.question_text" type="textarea" :rows="3" placeholder="请输入题目" />
        </el-form-item>
        <el-form-item label="题目类型" prop="question_type">
          <el-radio-group v-model="questionForm.question_type">
            <el-radio :value="1">单选题</el-radio>
            <el-radio :value="2">多选题</el-radio>
            <el-radio :value="3">判断题</el-radio>
            <el-radio :value="4">填空题</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="选项A" v-if="questionForm.question_type !== 3 && questionForm.question_type !== 4">
          <el-input v-model="questionForm.option_a" placeholder="选项A" />
        </el-form-item>
        <el-form-item label="选项B" v-if="questionForm.question_type !== 3 && questionForm.question_type !== 4">
          <el-input v-model="questionForm.option_b" placeholder="选项B" />
        </el-form-item>
        <el-form-item label="选项C" v-if="questionForm.question_type === 1 || questionForm.question_type === 2">
          <el-input v-model="questionForm.option_c" placeholder="选项C" />
        </el-form-item>
        <el-form-item label="选项D" v-if="questionForm.question_type === 1 || questionForm.question_type === 2">
          <el-input v-model="questionForm.option_d" placeholder="选项D" />
        </el-form-item>
        <el-form-item label="正确答案" prop="correct_answer">
          <el-input v-model="questionForm.correct_answer" placeholder="如：A 或 AB 或 对" />
        </el-form-item>
        <el-form-item label="解析">
          <el-input v-model="questionForm.explanation" type="textarea" :rows="2" placeholder="解析（选填）" />
        </el-form-item>
        <el-form-item label="难度">
          <el-rate v-model="questionForm.difficulty" :max="5" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="questionFormVisible = false">取消</el-button>
        <el-button type="primary" @click="handleQuestionSubmit" :loading="questionSubmitting">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import {
  getCourseList, createCourse, updateCourse, deleteCourse,
  getQuestionList, createQuestion, updateQuestion, deleteQuestion,
} from '@/api/training'
import type { Course, CourseCreate, CourseUpdate, Question, QuestionCreate } from '@/api/training'

const loading = ref(false)
const list = ref<Course[]>([])
const total = ref(0)
const dialogVisible = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const formRef = ref<FormInstance>()
const currentCourseId = ref<number>(0)

const filter = reactive({
  page: 1, page_size: 10, course_type: '' as string | undefined, status: undefined as number | undefined, keyword: '',
})

const form = reactive<CourseCreate>({
  course_code: '', course_name: '', course_type: '在线', description: '', cover_image_url: '',
  duration_minutes: 60, difficulty_level: 1, max_enrollment: 200, pass_score: 60, status: 0,
})

const rules = {
  course_code: [{ required: true, message: '请输入课程编号', trigger: 'blur' }],
  course_name: [{ required: true, message: '请输入课程名称', trigger: 'blur' }],
  duration_minutes: [{ required: true, message: '请输入时长', trigger: 'blur' }],
  pass_score: [{ required: true, message: '请输入及格分数', trigger: 'blur' }],
}

// 题目相关
const questionDialogVisible = ref(false)
const questionLoading = ref(false)
const questionList = ref<Question[]>([])
const questionTotal = ref(0)
const questionFormVisible = ref(false)
const questionIsEdit = ref(false)
const questionSubmitting = ref(false)
const qFormRef = ref<FormInstance>()

const questionForm = reactive({
  id: 0 as number,
  course_id: 0 as number,
  question_text: '' as string,
  question_type: 1 as number,
  option_a: '' as string,
  option_b: '' as string,
  option_c: '' as string,
  option_d: '' as string,
  correct_answer: '' as string,
  explanation: '' as string,
  difficulty: 1 as number,
  sort_order: 0 as number,
})

const qRules = {
  question_text: [{ required: true, message: '请输入题目', trigger: 'blur' }],
  question_type: [{ required: true, message: '请选择类型', trigger: 'change' }],
  correct_answer: [{ required: true, message: '请输入答案', trigger: 'blur' }],
}

function statusType(status: number) {
  const map: Record<number, string> = { 0: 'info', 1: 'success', 2: 'warning' }
  return map[status] || ''
}

function qTypeTag(type: number) {
  const map: Record<number, string> = { 1: '', 2: 'warning', 3: 'danger', 4: 'success' }
  return map[type] || ''
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getCourseList(filter)
    list.value = res.data.items
    total.value = res.data.total
  } finally {
    loading.value = false
  }
}

function resetFilter() {
  Object.assign(filter, { page: 1, course_type: '', status: undefined, keyword: '' })
  loadList()
}

function openCreateDialog() {
  isEdit.value = false
  Object.assign(form, { course_code: '', course_name: '', course_type: '在线', description: '', duration_minutes: 60, difficulty_level: 1, max_enrollment: 200, pass_score: 60, status: 0 })
  dialogVisible.value = true
}

function openEditDialog(row: Course) {
  isEdit.value = true
  Object.assign(form, { course_code: row.course_code, course_name: row.course_name, course_type: row.course_type, description: row.description, duration_minutes: row.duration_minutes, difficulty_level: row.difficulty_level, max_enrollment: row.max_enrollment, pass_score: row.pass_score, status: row.status })
  dialogVisible.value = true
}

async function handleSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      if (isEdit.value) {
        await updateCourse(currentCourseId.value, form as CourseUpdate)
        ElMessage.success('课程更新成功')
      } else {
        await createCourse(form)
        ElMessage.success('课程创建成功')
      }
      dialogVisible.value = false
      loadList()
    } finally {
      submitting.value = false
    }
  })
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该课程？', '提示', { type: 'warning' })
  await deleteCourse(id)
  ElMessage.success('删除成功')
  loadList()
}

async function openQuestions(courseId: number) {
  currentCourseId.value = courseId
  questionDialogVisible.value = true
  await loadQuestions()
}

async function loadQuestions() {
  questionLoading.value = true
  try {
    const res: any = await getQuestionList(currentCourseId.value, { page: 1, page_size: 20 })
    questionList.value = res.data.items
    questionTotal.value = res.data.total
  } finally {
    questionLoading.value = false
  }
}

function openQuestionDialog(row?: Question) {
  if (row) {
    questionIsEdit.value = true
    Object.assign(questionForm, { id: row.id, question_text: row.question_text, question_type: row.question_type, option_a: row.option_a, option_b: row.option_b, option_c: row.option_c, option_d: row.option_d, correct_answer: row.correct_answer, explanation: row.explanation, difficulty: row.difficulty, sort_order: row.sort_order })
  } else {
    questionIsEdit.value = false
    Object.assign(questionForm, { question_text: '', question_type: 1, option_a: '', option_b: '', option_c: '', option_d: '', correct_answer: '', explanation: '', difficulty: 1, sort_order: 0 })
  }
  questionFormVisible.value = true
}

async function handleQuestionSubmit() {
  if (!qFormRef.value) return
  await qFormRef.value.validate(async (valid) => {
    if (!valid) return
    questionSubmitting.value = true
    try {
      if (questionIsEdit.value && questionForm.id) {
        await updateQuestion(questionForm.id, questionForm as QuestionCreate)
        ElMessage.success('题目更新成功')
      } else {
        await createQuestion(currentCourseId.value, questionForm as QuestionCreate)
        ElMessage.success('题目添加成功')
      }
      questionFormVisible.value = false
      loadQuestions()
    } finally {
      questionSubmitting.value = false
    }
  })
}

async function handleDeleteQuestion(id: number) {
  await ElMessageBox.confirm('确定删除该题目？', '提示', { type: 'warning' })
  await deleteQuestion(id)
  ElMessage.success('删除成功')
  loadQuestions()
}

onMounted(loadList)
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filter-form { margin-bottom: 16px; }
.mt-4 { margin-top: 16px; }
.question-toolbar { display: flex; align-items: center; margin-bottom: 12px; }
.ml-auto { margin-left: auto; }
.text-gray-500 { color: #909399; }
.text-sm { font-size: 12px; }
</style>
