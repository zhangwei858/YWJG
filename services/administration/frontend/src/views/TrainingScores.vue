<template>
  <div class="training-scores">
    <el-row :gutter="16">
      <el-col :xs="24" :lg="16">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>成绩统计</span>
              <el-form inline>
                <el-form-item label="课程">
                  <el-select v-model="filter.course_id" placeholder="全部" clearable style="width: 160px" @change="loadData">
                    <el-option v-for="c in courseList" :key="c.id" :label="c.course_name" :value="c.id" />
                  </el-select>
                </el-form-item>
                <el-form-item>
                  <el-button type="primary" @click="loadData">查询</el-button>
                </el-form-item>
              </el-form>
            </div>
          </template>

          <el-table :data="list" v-loading="loading" stripe border>
            <el-table-column prop="physician_name" label="姓名" width="120" />
            <el-table-column prop="physician_code" label="工号" width="120" />
            <el-table-column prop="course_name" label="课程" min-width="160" show-overflow-tooltip />
            <el-table-column prop="exam_score" label="得分" width="80" align="center">
              <template #default="{ row }">
                <span :class="row.passed ? 'text-success' : 'text-danger'">{{ row.exam_score }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="passed" label="是否通过" width="100" align="center">
              <template #default="{ row }">
                <el-tag :type="row.passed ? 'success' : 'danger'" size="small">{{ row.passed ? '通过' : '未通过' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="submit_time" label="提交时间" width="170" />
          </el-table>

          <el-pagination
            class="mt-4"
            v-model:current-page="filter.page"
            v-model:page-size="filter.page_size"
            :total="total"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            @size-change="loadData"
            @current-change="loadData"
          />
        </el-card>
      </el-col>

      <el-col :xs="24" :lg="8">
        <el-card shadow="never" class="chart-card">
          <template #header>通过情况</template>
          <div ref="pieChartRef" class="chart-container"></div>
          <div class="stat-summary">
            <el-statistic title="总人数" :value="statistics.total" />
            <el-statistic title="通过人数" :value="statistics.passed_count" value-style="color: #67c23a" />
            <el-statistic title="未通过" :value="statistics.failed_count" value-style="color: #f56c6c" />
            <el-statistic title="平均分数" :value="statistics.avg_score.toFixed(1)" />
            <el-statistic title="通过率" :value="statistics.pass_rate + '%'" />
          </div>
        </el-card>

        <el-card shadow="never" class="chart-card mt-4">
          <template #header>分数分布</template>
          <div ref="barChartRef" class="chart-container"></div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { getScoreList, getScoreStatistics, getCourseList } from '@/api/training'
import type { Course, ScoreRecord } from '@/api/training'

const loading = ref(false)
const list = ref<ScoreRecord[]>([])
const total = ref(0)
const courseList = ref<Course[]>([])

const filter = reactive({ page: 1, page_size: 10, course_id: undefined as number | undefined })
const statistics = reactive({ total: 0, passed_count: 0, failed_count: 0, avg_score: 0, pass_rate: 0 })

const pieChartRef = ref<HTMLElement>()
const barChartRef = ref<HTMLElement>()
let pieChart: echarts.ECharts | null = null
let barChart: echarts.ECharts | null = null

async function loadCourses() {
  const res: any = await getCourseList({ page_size: 100 })
  courseList.value = res.items
}

async function loadData() {
  loading.value = true
  try {
    const [scoreRes, statRes]: any[] = await Promise.all([
      getScoreList(filter),
      getScoreStatistics(filter.course_id),
    ])
    list.value = scoreRes.items
    total.value = scoreRes.total
    Object.assign(statistics, statRes)
    updateCharts()
  } finally {
    loading.value = false
  }
}

function updateCharts() {
  // 饼图
  if (pieChartRef.value) {
    if (!pieChart) pieChart = echarts.init(pieChartRef.value)
    pieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: 10 },
      series: [{
        type: 'pie',
        radius: ['40%', '70%'],
        avoidLabelOverlap: false,
        itemStyle: { borderRadius: 10, borderColor: '#fff', borderWidth: 2 },
        label: { show: true, formatter: '{b}\n{d}%' },
        data: [
          { value: statistics.passed_count, name: '通过', itemStyle: { color: '#67c23a' } },
          { value: statistics.failed_count, name: '未通过', itemStyle: { color: '#f56c6c' } },
        ],
      }],
    })
  }

  // 柱状图 - 分数段分布（5 个分数桶与 xAxis 5 类目一一对应）
  if (barChartRef.value) {
    if (!barChart) barChart = echarts.init(barChartRef.value)
    const dist = [0, 0, 0, 0, 0] // <60, 60-69, 70-79, 80-89, >=90
    list.value.forEach(r => {
      const s = r.exam_score || 0
      if (s < 60) dist[0]++
      else if (s < 70) dist[1]++
      else if (s < 80) dist[2]++
      else if (s < 90) dist[3]++
      else dist[4]++
    })
    barChart.setOption({
      tooltip: { trigger: 'axis' },
      xAxis: { type: 'category', data: ['0-59', '60-69', '70-79', '80-89', '90-100'] },
      yAxis: { type: 'value' },
      series: [{
        type: 'bar',
        data: dist.map((v, i) => ({ value: v, itemStyle: { color: i === 0 ? '#f56c6c' : '#409eff' } })),
        barWidth: '50%',
      }],
    })
  }
}

onMounted(() => {
  // 请求类异常由 request 拦截器统一弹出提示，catch 静默避免未处理 rejection
  loadData().catch(() => { /* 静默 */ })
  loadCourses().catch(() => { /* 静默 */ })
})
const handleResize = () => {
  pieChart?.resize()
  barChart?.resize()
}
window.addEventListener('resize', handleResize)
onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  pieChart?.dispose()
  barChart?.dispose()
  pieChart = null
  barChart = null
})
</script>

<style scoped>
.card-header { display: flex; justify-content: space-between; align-items: center; }
.chart-card { margin-bottom: 16px; }
.chart-container { width: 100%; height: 260px; }
.stat-summary { display: flex; flex-wrap: wrap; justify-content: space-around; margin-top: 16px; padding-top: 16px; border-top: 1px solid #ebeef5; }
.mt-4 { margin-top: 16px; }
.text-success { color: #67c23a; font-weight: bold; }
.text-danger { color: #f56c6c; font-weight: bold; }
</style>
