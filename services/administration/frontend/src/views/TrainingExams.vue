<template>
  <div class="training-exams">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>考试管理</span>
          <el-button type="primary" :icon="Plus" @click="openCreateDialog">创建考试</el-button>
        </div>
      </template>

      <el-table :data="exams" v-loading="loading" stripe border>
        <el-table-column prop="exam_no" label="考试编号" width="160" />
        <el-table-column prop="title" label="考试名称" min-width="200" show-overflow-tooltip />
        <el-table-column prop="course_name" label="关联课程" width="160" show-overflow-tooltip />
        <el-table-column prop="time_limit" label="时间限制" width="100">
          <template #default="{ row }">{{ row.time_limit }} 分钟</template>
        </el-table-column>
        <el-table-column prop="passing_score" label="及格分" width="80" />
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="examStatusType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="started_count" label="已参加" width="80" />
        <el-table-column prop="completed_count" label="已完成" width="80" />
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewDetails(row.id)">详情</el-button>
            <el-button v-if="row.status === 0" size="small" type="primary" link @click="startExam(row)">开始考试</el-button>
            <el-button v-if="row.status === 1" size="small" type="success" link @click="viewResults(row.id)">查看成绩</el-button>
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
        @size-change="loadExams"
        @current-change="loadExams"
      />
    </el-card>

    <!-- 创建考试弹窗 -->
    <el-dialog v-model="createVisible" title="创建考试" width="600px" destroy-on-close>
      <el-form ref="createFormRef" :model="createForm" :rules="createRules" label-width="100px">
        <el-form-item label="考试名称" prop="title">
          <el-input v-model="createForm.title" placeholder="请输入考试名称" />
        </el-form-item>
        <el-form-item label="关联课程" prop="course_id">
          <el-select v-model="createForm.course_id" placeholder="选择课程" style="width: 100%" filterable @change="onCourseChange">
            <el-option v-for="c in courseList" :key="c.id" :label="c.course_name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="时间限制" prop="time_limit">
          <el-input-number v-model="createForm.time_limit" :min="10" :max="300" style="width: 150px" />
          <span class="ml-2">分钟</span>
        </el-form-item>
        <el-form-item label="及格分数" prop="passing_score">
          <el-input-number v-model="createForm.passing_score" :min="0" :max="100" style="width: 120px" />
        </el-form-item>
        <el-form-item label="开始时间">
          <el-date-picker v-model="createForm.start_time" type="datetime" placeholder="选填" style="width: 220px" />
        </el-form-item>
        <el-form-item label="结束时间">
          <el-date-picker v-model="createForm.end_time" type="datetime" placeholder="选填" style="width: 220px" />
        </el-form-item>
        <el-form-item label="随机抽题">
          <el-switch v-model="createForm.random" />
          <span class="ml-2 text-gray-400 text-sm">开启后从题库随机抽题</span>
        </el-form-item>
        <el-form-item label="抽题数量" v-if="createForm.random">
          <el-input-number v-model="createForm.question_count" :min="1" :max="100" style="width: 120px" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 考试详情弹窗 -->
    <el-dialog v-model="detailVisible" title="考试详情" width="700px" destroy-on-close>
      <el-descriptions :column="2" border v-if="examDetail">
        <el-descriptions-item label="考试编号">{{ examDetail.exam_no }}</el-descriptions-item>
        <el-descriptions-item label="考试名称">{{ examDetail.title }}</el-descriptions-item>
        <el-descriptions-item label="关联课程">{{ examDetail.course_name }}</el-descriptions-item>
        <el-descriptions-item label="时间限制">{{ examDetail.time_limit }} 分钟</el-descriptions-item>
        <el-descriptions-item label="及格分数">{{ examDetail.passing_score }} 分</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="examStatusType(examDetail.status)" size="small">{{ examDetail.status_name }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="开始时间">{{ examDetail.start_time || '未设置' }}</el-descriptions-item>
        <el-descriptions-item label="结束时间">{{ examDetail.end_time || '未设置' }}</el-descriptions-item>
        <el-descriptions-item label="已参加">{{ examDetail.started_count }} 人</el-descriptions-item>
        <el-descriptions-item label="已完成">{{ examDetail.completed_count }} 人</el-descriptions-item>
      </el-descriptions>
    </el-dialog>

    <!-- 在线考试弹窗 -->
    <el-dialog v-model="examDialogVisible" title="在线考试" width="800px" destroy-on-close>
      <div v-if="examContent" class="exam-content">
        <div class="exam-header">
          <span>剩余时间：<strong class="text-primary">{{ remainingTime }}</strong></span>
          <span class="ml-4">进度：{{ answeredCount }}/{{ examContent.total_questions }}</span>
        </div>
        <div v-for="(q, idx) in examContent.questions" :key="q.id" class="question-card">
          <div class="question-title">
            <el-tag size="small" :type="qTypeTag(q.question_type)" class="mr-2">{{ q.question_type_name }}</el-tag>
            <span>{{ idx + 1 }}. {{ q.question_text }}</span>
          </div>
          <div class="question-options">
            <el-radio-group v-if="q.question_type === 1 || q.question_type === 3" v-model="userAnswers[q.id]">
              <el-radio v-if="q.option_a" :value="q.option_a">{{ q.option_a }}</el-radio>
              <el-radio v-if="q.option_b" :value="q.option_b">{{ q.option_b }}</el-radio>
              <el-radio v-if="q.option_c" :value="q.option_c">{{ q.option_c }}</el-radio>
              <el-radio v-if="q.option_d" :value="q.option_d">{{ q.option_d }}</el-radio>
            </el-radio-group>
            <el-checkbox-group v-if="q.question_type === 2" v-model="userMultiAnswers[q.id]">
              <el-checkbox v-if="q.option_a" :label="q.option_a">{{ q.option_a }}</el-checkbox>
              <el-checkbox v-if="q.option_b" :label="q.option_b">{{ q.option_b }}</el-checkbox>
              <el-checkbox v-if="q.option_c" :label="q.option_c">{{ q.option_c }}</el-checkbox>
              <el-checkbox v-if="q.option_d" :label="q.option_d">{{ q.option_d }}</el-checkbox>
            </el-checkbox-group>
            <el-input v-if="q.question_type === 4" v-model="userAnswers[q.id]" placeholder="请输入答案" />
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="examDialogVisible = false">放弃考试</el-button>
        <el-button type="primary" @click="submitExam" :loading="submitting">提交答卷</el-button>
      </template>
    </el-dialog>

    <!-- 考试结果弹窗 -->
    <el-dialog v-model="resultVisible" title="考试成绩" width="500px" destroy-on-close>
      <div v-if="examResult" class="text-center">
        <el-result :icon="examResult.passed ? 'success' : 'error'" :title="examResult.passed ? '恭喜通过' : '未通过'" :subtitle="'得分：' + examResult.score + ' 分'">
          <template #sub-title>
            <p>正确率：{{ ((examResult.correct_count / examResult.total_questions) * 100).toFixed(1) }}%</p>
            <p>提交时间：{{ examResult.submit_time }}</p>
          </template>
        </el-result>
      </div>
      <template #footer>
        <el-button type="primary" @click="resultVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { getCourseList } from '@/api/training'
import type { Course } from '@/api/training'

const router = useRouter()
const loading = ref(false)
const exams = ref<any[]>([])
const total = ref(0)
const filter = reactive({ page: 1, page_size: 10 })

const createVisible = ref(false)
const createFormRef = ref()
const submitting = ref(false)
const courseList = ref<Course[]>([])

const createForm = reactive({
  title: '', course_id: undefined as number | undefined, time_limit: 60, passing_score: 60,
  start_time: null as any, end_time: null as any, random: false, question_count: 20,
})

const createRules = {
  title: [{ required: true, message: '请输入考试名称', trigger: 'blur' }],
  course_id: [{ required: true, message: '请选择关联课程', trigger: 'change' }],
  time_limit: [{ required: true, message: '请设置时间限制', trigger: 'change' }],
}

const detailVisible = ref(false)
const examDetail = ref<any>(null)
const examDialogVisible = ref(false)
const examContent = ref<any>(null)
const userAnswers = ref<Record<string, string>>({})
const userMultiAnswers = ref<Record<string, string[]>>({})
const currentEnrollmentId = ref(0)
const timer = ref<any>(null)
const remainingTime = ref('')
const resultVisible = ref(false)
const examResult = ref<any>(null)

const answeredCount = computed(() => {
  let count = 0
  for (const key in userAnswers.value) count++
  for (const key in userMultiAnswers.value) if (userMultiAnswers.value[key]?.length) count++
  return count
})

function examStatusType(s: number) {
  const map: Record<number, string> = { 0: 'info', 1: 'success', 2: 'warning' }
  return map[s] || ''
}

function qTypeTag(t: number) {
  const map: Record<number, string> = { 1: '', 2: 'warning', 3: 'danger', 4: 'success' }
  return map[t] || ''
}

async function loadExams() {
  loading.value = true
  try {
    // 模拟列表数据（实际项目需对接API）
    exams.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

async function loadCourses() {
  const res: any = await getCourseList({ page_size: 100 })
  courseList.value = res.data.items
}

function openCreateDialog() {
  Object.assign(createForm, { title: '', course_id: undefined, time_limit: 60, passing_score: 60, start_time: null, end_time: null, random: false, question_count: 20 })
  createVisible.value = true
}

async function onCourseChange() {
  // 课程变更时重置抽题数量
  if (createForm.course_id) {
    const res: any = await getCourseList({ page_size: 100 })
    const course = res.data.items.find((c: any) => c.id === createForm.course_id)
    if (course) createForm.question_count = Math.min(createForm.question_count, course.question_count || 0)
  }
}

async function handleSubmit() {
  if (!createFormRef.value) return
  await createFormRef.value.validate(async (valid: boolean) => {
    if (!valid) return
    submitting.value = true
    try {
      ElMessage.success('考试创建成功（模拟）')
      createVisible.value = false
    } finally {
      submitting.value = false
    }
  })
}

function viewDetails(id: number) {
  examDetail.value = { exam_no: 'EXM001', title: '模拟题', course_name: '模拟课程', time_limit: 60, passing_score: 60, status: 0, status_name: '未开始', started_count: 0, completed_count: 0, start_time: null, end_time: null }
  detailVisible.value = true
}

function viewResults(id: number) {
  // 跳转成绩页
  router.push('/training/scores')
}

async function startExam(row: any) {
  // 模拟开始考试
  examContent.value = {
    enrollment_id: 1, course_id: row.course_id,
    questions: [
      { id: 1, question_type: 1, question_type_name: '单选题', question_text: '医院感染管理的重点部门是？', option_a: '手术室', option_b: 'ICU', option_c: '新生儿室', option_d: '以上都是', difficulty: 2 },
      { id: 2, question_type: 2, question_type_name: '多选题', question_text: '以下哪些属于医院感染？', option_a: '住院患者感染', option_b: '医务人员感染', option_c: '陪护人员感染', option_d: '社区获得性感染', difficulty: 3 },
      { id: 3, question_type: 3, question_type_name: '判断题', question_text: '手卫生是预防医院感染最简单有效的措施。', option_a: '对', option_b: '错', difficulty: 1 },
    ],
    total_questions: 3,
  }
  userAnswers.value = {}
  userMultiAnswers.value = {}
  currentEnrollmentId.value = 1
  examDialogVisible.value = true
  startTimer(60)
}

function startTimer(minutes: number) {
  let seconds = minutes * 60
  const update = () => {
    const m = Math.floor(seconds / 60)
    const s = seconds % 60
    remainingTime.value = `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`
    if (seconds <= 0) {
      clearInterval(timer.value)
      submitExam()
    } else {
      seconds--
    }
  }
  update()
  timer.value = setInterval(update, 1000)
}

async function submitExam() {
  if (timer.value) clearInterval(timer.value)
  // 模拟提交
  examResult.value = { score: 80, passed: true, total_questions: 3, correct_count: 2, submit_time: new Date().toLocaleString() }
  examDialogVisible.value = false
  resultVisible.value = true
  ElMessage.success('考试提交成功')
}

onMounted(() => { loadExams(); loadCourses() })
</script>

<style scoped>
.card-header { display: flex; justify-content: space-between; align-items: center; }
.mt-4 { margin-top: 16px; }
.ml-2 { margin-left: 8px; }
.ml-4 { margin-left: 16px; }
.mr-2 { margin-right: 8px; }
.text-primary { color: #409eff; }
.text-gray-400 { color: #909399; }
.text-sm { font-size: 12px; }
.text-center { text-align: center; }
.exam-content { padding: 16px 0; }
.exam-header { display: flex; gap: 24px; padding: 12px; background: #f5f7fa; border-radius: 4px; margin-bottom: 16px; }
.question-card { padding: 16px; border: 1px solid #ebeef5; border-radius: 4px; margin-bottom: 12px; }
.question-title { font-weight: 500; margin-bottom: 12px; }
.question-options { padding-left: 20px; }
</style>
