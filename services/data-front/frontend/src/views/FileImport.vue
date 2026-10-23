<template>
  <div class="page-container">
    <el-card shadow="never" class="page-card">
      <template #header>
        <span class="card-title">绩效回传文件导入（CMS_V_BRXX / CMS_V_KSZS 月度文件）</span>
      </template>

      <el-alert
        class="mb-md"
        type="info"
        :closable="false"
        show-icon
        title="仅文件导入型接口可上传（xlsx/xls/csv，≤50MB）；同一文件哈希重复上传将被幂等拒绝；列头与接口规范不符时逐条报错。"
      />

      <!-- 上传区 -->
      <el-form :inline="true" class="mb-md">
        <el-form-item label="目标接口">
          <el-select v-model="uploadViewCode" placeholder="选择文件导入型视图" style="width: 280px">
            <el-option
              v-for="v in fileViews"
              :key="v.view_code"
              :label="`${v.view_code} ${v.view_name}`"
              :value="v.view_code"
            />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-upload
            :show-file-list="false"
            :auto-upload="false"
            :on-change="onFileChange"
            accept=".xlsx,.xls,.csv"
          >
            <el-button icon="Upload">{{ selectedFile?.name || '选择文件' }}</el-button>
          </el-upload>
        </el-form-item>
        <el-form-item>
          <el-button
            type="primary"
            :loading="uploading"
            :disabled="!uploadViewCode || !selectedFile"
            @click="onUpload"
          >开始导入</el-button>
        </el-form-item>
      </el-form>

      <!-- 导入结果 -->
      <el-result
        v-if="lastResult"
        :icon="lastResult.status === 'success' ? 'success' : 'error'"
        :title="`导入${lastResult.status === 'success' ? '成功' : '失败'}`"
      >
        <template #sub-title>
          <p>总行数 {{ lastResult.total_rows }} · 写入 {{ lastResult.inserted }} · 错误 {{ lastResult.error_rows }}</p>
          <p v-if="lastResult.batch_id" class="text-secondary">批次号：{{ lastResult.batch_id }}</p>
        </template>
        <template #extra v-if="lastResult.errors?.length">
          <el-alert type="error" :closable="false" class="error-list">
            <div v-for="(e, i) in lastResult.errors.slice(0, 20)" :key="i" class="mono">{{ e }}</div>
            <div v-if="lastResult.errors.length > 20" class="text-secondary">
              ... 共 {{ lastResult.errors.length }} 条错误
            </div>
          </el-alert>
        </template>
      </el-result>

      <el-divider />

      <!-- 历史记录 -->
      <h4 class="mb-md">导入历史</h4>
      <el-table :data="records" v-loading="loadingHistory" stripe size="small">
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="view_code" label="接口" min-width="140" class-name="mono" />
        <el-table-column prop="file_name" label="文件名" min-width="200" show-overflow-tooltip />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="importStatusTag(row.status)">{{ importStatusName(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="error_msg" label="错误信息" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="text-secondary">{{ row.error_msg || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="batch_id" label="批次" width="80" align="center" />
        <el-table-column label="导入时间" width="150">
          <template #default="{ row }">
            <span style="font-size: 12px">{{ fmt(row.created_at) }}</span>
          </template>
        </el-table-column>
      </el-table>

      <!-- 改前固定 LIMIT 200：第 201 条导入记录在界面上不存在，也不告诉用户被截断 -->
      <el-pagination
        class="mt-md"
        layout="total, prev, pager, next"
        :total="historyTotal"
        :current-page="historyPage"
        :page-size="historySize"
        @current-change="onHistoryPage"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import dayjs from 'dayjs'
import type { UploadFile } from 'element-plus'
import { listViews, type ViewDef } from '@/api/views'
import { listImports, uploadImport, type ImportRecord, type ImportResult } from '@/api/imports'

const fileViews = ref<ViewDef[]>([])
const uploadViewCode = ref('')
const selectedFile = ref<File | null>(null)
const uploading = ref(false)
const lastResult = ref<ImportResult | null>(null)
const records = ref<ImportRecord[]>([])
const historyTotal = ref(0)
const historyPage = ref(1)
const historySize = ref(50)
const loadingHistory = ref(false)
let timer: number | undefined

function fmt(t: string): string {
  return t ? dayjs(t).format('MM-DD HH:mm:ss') : ''
}

const STATUS_NAMES: Record<string, string> = {
  pending: '待处理', parsing: '解析中', success: '成功',
  partial: '部分成功', failed: '失败', duplicate: '重复文件',
}
const STATUS_TAGS: Record<string, string> = {
  pending: 'info', parsing: 'primary', success: 'success',
  partial: 'warning', failed: 'danger', duplicate: 'warning',
}
function importStatusName(s: string) { return STATUS_NAMES[s] || s }
function importStatusTag(s: string) { return STATUS_TAGS[s] || 'info' }

async function loadFileViews() {
  // 下拉选项需要全集，取满单页上限即可（文件导入型视图是个位数量级）
  const res = await listViews({ page_size: 500 })
  fileViews.value = res.items.filter((v) => v.sync_mode === 'file_import')
}

async function loadHistory() {
  loadingHistory.value = true
  try {
    const res = await listImports({ page: historyPage.value, page_size: historySize.value })
    records.value = res.items
    historyTotal.value = res.total
  } finally {
    loadingHistory.value = false
  }
}

function onHistoryPage(p: number) {
  historyPage.value = p
  loadHistory()
}

function onFileChange(file: UploadFile) {
  selectedFile.value = file.raw || null
  lastResult.value = null
}

async function onUpload() {
  if (!selectedFile.value || !uploadViewCode.value) return
  uploading.value = true
  try {
    const res = await uploadImport(uploadViewCode.value, selectedFile.value)
    lastResult.value = res
    if (res.status === 'success') {
      ElMessage.success(`导入成功：写入 ${res.inserted} 行`)
    } else if (res.status === 'partial') {
      ElMessage.warning(`部分成功：${res.inserted} 行写入，${res.error_rows} 行错误`)
    } else {
      ElMessage.error('导入失败，详见错误信息')
    }
    selectedFile.value = null
    historyPage.value = 1
    await loadHistory()
  } finally {
    uploading.value = false
  }
}

onMounted(() => {
  loadFileViews()
  loadHistory()
  timer = window.setInterval(loadHistory, 30000)
})

onUnmounted(() => {
  if (timer) window.clearInterval(timer)
})
</script>

<style scoped>
.card-title {
  font-size: 15px;
  font-weight: 600;
}
.error-list {
  max-height: 240px;
  overflow-y: auto;
  text-align: left;
}
</style>
