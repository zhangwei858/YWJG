<template>
  <div class="notice-detail">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>通知详情</span>
          <el-button :icon="ArrowLeft" @click="goBack">返回</el-button>
        </div>
      </template>

      <div v-loading="loading">
        <div v-if="detail" class="notice-content">
          <h2 class="title">{{ detail.title }}</h2>
          <el-descriptions :column="3" border size="small">
            <el-descriptions-item label="类型">
              <el-tag :type="typeTagType(detail.notice_type)" size="small">{{ detail.notice_type_name }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="范围">{{ detail.target_scope_name }}</el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="statusTagType(detail.status)" size="small">{{ detail.status_name }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="发布人">{{ detail.publisher_name || '-' }}</el-descriptions-item>
            <el-descriptions-item label="发布时间">{{ detail.published_at || '-' }}</el-descriptions-item>
            <el-descriptions-item label="过期日期">{{ detail.expire_date || '-' }}</el-descriptions-item>
          </el-descriptions>

          <el-divider content-position="left">通知内容</el-divider>
          <div class="content-body">{{ detail.content }}</div>

          <el-divider content-position="left">
            <span>已阅统计 ({{ readStats.read_count }})</span>
          </el-divider>
          <el-table :data="readStats.readers" stripe size="small" max-height="300">
            <el-table-column type="index" label="#" width="50" />
            <el-table-column prop="real_name" label="姓名" width="120" />
            <el-table-column prop="read_at" label="阅读时间" />
          </el-table>
        </div>
        <el-empty v-else-if="!loading" description="未找到通知" />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import {
  getNotice, markNoticeRead, getNoticeReadStats,
  type NoticeDetail, type NoticeReadStats,
} from '@/api/notice'

const route = useRoute()
const router = useRouter()

const detail = ref<NoticeDetail | null>(null)
const readStats = reactive<NoticeReadStats>({ notice_id: 0, read_count: 0, readers: [] })
const loading = ref(false)

function typeTagType(t: string) {
  return ({ general: '', urgent: 'danger', policy: 'warning', red_header: 'success' } as const)[t] || 'info'
}
function statusTagType(s: number) {
  return ({ 1: 'info', 2: 'success', 3: 'warning' } as const)[s] || 'info'
}

function goBack() {
  router.push('/notices')
}

async function loadDetail() {
  const id = Number(route.params.id)
  if (!id) return
  loading.value = true
  try {
    const res: any = await getNotice(id)
    detail.value = res
    // 自动标记已阅（仅已发布通知）
    if (detail.value && detail.value.status === 2) {
      try { await markNoticeRead(id) } catch { /* 静默 */ }
    }
    // 加载已阅统计
    try {
      const statsRes: any = await getNoticeReadStats(id)
      if (statsRes.data) {
        readStats.notice_id = statsRes.data.notice_id
        readStats.read_count = statsRes.data.read_count
        readStats.readers = statsRes.data.readers || []
      }
    } catch { /* 静默 */ }
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(loadDetail)
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.notice-content .title {
  margin: 0 0 16px;
  font-size: 20px;
  color: #303133;
  text-align: center;
}
.content-body {
  white-space: pre-wrap;
  line-height: 1.8;
  padding: 12px;
  background: #fafafa;
  border-radius: 4px;
  min-height: 120px;
}
</style>
