<template>
  <div class="training-exams">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>考试记录</span>
        </div>
      </template>

      <el-table :data="exams" v-loading="loading" stripe border>
        <el-table-column prop="enrollment_id" label="报名编号" width="110" />
        <el-table-column prop="course_name" label="课程名称" min-width="200" show-overflow-tooltip />
        <el-table-column prop="physician_name" label="考试医师" width="120" show-overflow-tooltip />
        <el-table-column prop="exam_score" label="得分" width="90">
          <template #default="{ row }">
            <el-tag :type="row.passed ? 'success' : 'danger'" size="small">{{ row.exam_score }} 分</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="passed" label="结果" width="90">
          <template #default="{ row }">
            <el-tag :type="row.passed ? 'success' : 'danger'" size="small">{{ row.passed ? '通过' : '未通过' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="duration_seconds" label="用时" width="100">
          <template #default="{ row }">{{ Math.round((row.duration_seconds || 0) / 60) }} 分钟</template>
        </el-table-column>
        <el-table-column prop="submit_time" label="提交时间" width="170" show-overflow-tooltip />
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewDetails(row)">详情</el-button>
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

    <!-- 考试记录详情弹窗 -->
    <el-dialog v-model="detailVisible" title="考试记录详情" width="600px" destroy-on-close>
      <el-descriptions :column="2" border v-if="examDetail">
        <el-descriptions-item label="报名编号">{{ examDetail.enrollment_id }}</el-descriptions-item>
        <el-descriptions-item label="课程名称">{{ examDetail.course_name }}</el-descriptions-item>
        <el-descriptions-item label="考试医师">{{ examDetail.physician_name }}</el-descriptions-item>
        <el-descriptions-item label="工号">{{ examDetail.physician_code || '-' }}</el-descriptions-item>
        <el-descriptions-item label="得分">{{ examDetail.exam_score }} 分</el-descriptions-item>
        <el-descriptions-item label="结果">
          <el-tag :type="examDetail.passed ? 'success' : 'danger'" size="small">{{ examDetail.passed ? '通过' : '未通过' }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="用时">{{ Math.round((examDetail.duration_seconds || 0) / 60) }} 分钟</el-descriptions-item>
        <el-descriptions-item label="提交时间">{{ examDetail.submit_time || '-' }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { getScoreList } from '@/api/training'

const loading = ref(false)
const exams = ref<any[]>([])
const total = ref(0)
const filter = reactive({ page: 1, page_size: 10 })

const detailVisible = ref(false)
const examDetail = ref<any>(null)

async function loadExams() {
  loading.value = true
  try {
    const res: any = await getScoreList({ page: filter.page, page_size: filter.page_size })
    exams.value = res?.items || []
    total.value = res?.total || 0
  } finally {
    loading.value = false
  }
}

function viewDetails(row: any) {
  examDetail.value = row
  detailVisible.value = true
}

onMounted(() => { loadExams() })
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
