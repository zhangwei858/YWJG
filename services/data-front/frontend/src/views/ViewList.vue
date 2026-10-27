<template>
  <div class="page-container">
    <el-card shadow="never" class="page-card">
      <template #header>
        <div class="flex-between">
          <span class="card-title">视图清单（对外接口 23 项）</span>
          <el-select v-model="statusFilter" placeholder="全部状态" clearable style="width: 160px" @change="onFilterChange">
            <el-option label="草稿 draft" value="draft" />
            <el-option label="映射中 mapping" value="mapping" />
            <el-option label="试跑通过 tested" value="tested" />
            <el-option label="上线 live" value="live" />
            <el-option label="暂停 paused" value="paused" />
            <el-option label="异常 error" value="error" />
          </el-select>
        </div>
      </template>

      <el-alert
        class="mb-md"
        type="warning"
        :closable="false"
        show-icon
        title="TEMP 临时方案：「同名直通 + 自动生成 DDL」仅用于开荒期降低对接门槛，后续将重构为强类型映射，详见设计方案 3.4 节。"
      />

      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="view_code" label="视图编码" min-width="150">
          <template #default="{ row }">
            <span class="mono">{{ row.view_code }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="view_name" label="视图名称" min-width="160" show-overflow-tooltip />
        <el-table-column prop="category" label="分类" width="100" />
        <el-table-column prop="source_conn_name" label="源连接" width="120">
          <template #default="{ row }">
            <span v-if="row.source_conn_name">{{ row.source_conn_name }}</span>
            <span v-else class="text-secondary">未指定</span>
          </template>
        </el-table-column>
        <el-table-column label="同步方式" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="modeTag(row.sync_mode)">{{ modeName(row.sync_mode) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="statusTag(row.status)">{{ statusName(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="field_count" label="字段数" width="75" align="center" />
        <el-table-column label="水位" min-width="140">
          <template #default="{ row }">
            <el-tooltip v-if="row.watermark_value" :content="`更新于 ${row.watermark_at}`" placement="top">
              <span class="mono">{{ row.watermark_value }}</span>
            </el-tooltip>
            <span v-else class="text-secondary">-</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="130" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="goMapping(row)">配置映射</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        class="mt-md"
        layout="total, prev, pager, next, jumper"
        :total="total"
        :page-size="pageSize"
        :current-page="page"
        @current-change="onPageChange"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { listViews, type ViewDef } from '@/api/views'

const router = useRouter()
const loading = ref(false)
const rows = ref<ViewDef[]>([])
const statusFilter = ref('')
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)

async function load() {
  loading.value = true
  try {
    const res = await listViews({
      status: statusFilter.value || undefined,
      page: page.value,
      page_size: pageSize.value,
    })
    rows.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function onFilterChange() {
  page.value = 1
  load()
}

function onPageChange(p: number) {
  page.value = p
  load()
}

function goMapping(row: ViewDef) {
  router.push(`/views/mapping/${row.id}`)
}

const MODE_NAMES: Record<string, string> = {
  incremental: '增量',
  full: '全量',
  group_refresh: '整组刷新',
  file_import: '文件导入',
}
const MODE_TAGS: Record<string, string> = {
  incremental: 'success',
  full: 'primary',
  group_refresh: 'warning',
  file_import: 'info',
}
function modeName(m: string) { return MODE_NAMES[m] || m }
function modeTag(m: string) { return MODE_TAGS[m] || 'info' }

const STATUS_NAMES: Record<string, string> = {
  draft: '草稿',
  mapping: '映射中',
  tested: '试跑通过',
  live: '上线',
  paused: '暂停',
  error: '异常',
}
const STATUS_TAGS: Record<string, string> = {
  draft: 'info',
  mapping: 'primary',
  tested: 'success',
  live: 'success',
  paused: 'warning',
  error: 'danger',
}
function statusName(s: string) { return STATUS_NAMES[s] || s }
function statusTag(s: string) { return STATUS_TAGS[s] || 'info' }

onMounted(load)
</script>

<style scoped>
.card-title {
  font-size: 15px;
  font-weight: 600;
}
</style>
