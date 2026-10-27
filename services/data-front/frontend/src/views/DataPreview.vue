<template>
  <div class="page-container">
    <el-card shadow="never" class="page-card">
      <template #header>
        <div class="flex-between">
          <span class="card-title">ods 贴源数据预览</span>
          <el-select
            v-model="selectedTable"
            filterable
            placeholder="选择 ods 表"
            style="width: 280px"
            @change="onTableChange"
          >
            <el-option
              v-for="t in tables"
              :key="t.table_name"
              :label="`${t.table_name}（${t.col_count} 列）`"
              :value="t.table_name"
            />
          </el-select>
        </div>
      </template>

      <el-alert
        class="mb-md"
        type="info"
        :closable="false"
        show-icon
        title="仅白名单 ods 表可预览；姓名/身份证/电话/病案号/详细住址等敏感列已脱敏，其他文本截断至 120 字符。单页最多展示 80 列、最多翻到前 10000 行。"
      />

      <template v-if="selectedTable">
        <div class="flex-between mb-md">
          <span class="text-secondary">
            {{ selectedTable }} · 共 {{ total }} 行 · 第 {{ page }} / {{ totalPages }} 页
            <template v-if="total > PREVIEW_MAX_OFFSET">
              （预览最多翻到前 {{ PREVIEW_MAX_OFFSET }} 行）
            </template>
          </span>
          <el-pagination
            v-model:current-page="page"
            :page-size="pageSize"
            :total="pageTotal"
            layout="prev, pager, next, jumper"
            @current-change="loadRows"
          />
        </div>
        <el-alert
          v-if="columnsTruncated"
          class="mb-md"
          type="warning"
          :closable="false"
          show-icon
          :title="`该表共 ${totalColumns} 列，预览仅展示前 ${cols.length} 列；其余列请走同步落数后自行查询。`"
        />
        <el-table :data="rows" v-loading="loading" stripe size="small" max-height="560">
          <el-table-column
            v-for="col in cols"
            :key="col"
            :prop="col"
            :label="col"
            min-width="130"
            show-overflow-tooltip
          >
            <template #default="{ row }">
              <span class="mono">{{ row[col] ?? '-' }}</span>
            </template>
          </el-table-column>
        </el-table>
      </template>
      <el-empty v-else description="请选择要预览的 ods 表" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  PREVIEW_MAX_OFFSET,
  listPreviewTables,
  previewTable,
  type PreviewTable,
} from '@/api/preview'

const tables = ref<PreviewTable[]>([])
const selectedTable = ref('')
const loading = ref(false)
const rows = ref<Array<Record<string, unknown>>>([])
const cols = ref<string[]>([])
const total = ref(0)
const totalColumns = ref(0)
const columnsTruncated = ref(false)
const page = ref(1)
const pageSize = 50

const pageTotal = computed(() => Math.min(total.value, PREVIEW_MAX_OFFSET + pageSize))
const totalPages = computed(() => Math.max(1, Math.ceil(pageTotal.value / pageSize)))

async function loadTables() {
  tables.value = await listPreviewTables()
}

async function loadRows() {
  if (!selectedTable.value) return
  loading.value = true
  try {
    const res = await previewTable(selectedTable.value, page.value, pageSize)
    rows.value = res.rows
    cols.value = res.columns
    total.value = res.total
    totalColumns.value = res.total_columns
    columnsTruncated.value = res.columns_truncated
  } finally {
    loading.value = false
  }
}

function onTableChange() {
  page.value = 1
  rows.value = []
  cols.value = []
  columnsTruncated.value = false
  loadRows()
}

onMounted(loadTables)
</script>

<style scoped>
.card-title {
  font-size: 15px;
  font-weight: 600;
}
</style>
