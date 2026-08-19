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
        title="仅白名单 ods 表可预览；身份证/电话等敏感列已自动脱敏（前3后4），单元格内容截断至 120 字符。"
      />

      <template v-if="selectedTable">
        <div class="flex-between mb-md">
          <span class="text-secondary">
            {{ selectedTable }} · 共 {{ total }} 行 · 第 {{ page }} / {{ totalPages }} 页
          </span>
          <el-pagination
            v-model:current-page="page"
            :page-size="pageSize"
            :total="total"
            layout="prev, pager, next, jumper"
            @current-change="loadRows"
          />
        </div>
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
import { listPreviewTables, previewTable, type PreviewTable } from '@/api/preview'

const tables = ref<PreviewTable[]>([])
const selectedTable = ref('')
const loading = ref(false)
const rows = ref<Array<Record<string, any>>>([])
const total = ref(0)
const page = ref(1)
const pageSize = 50

const cols = computed<string[]>(() => {
  return rows.value.length ? Object.keys(rows.value[0]) : []
})
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

async function loadTables() {
  tables.value = (await listPreviewTables()) as any
}

async function loadRows() {
  if (!selectedTable.value) return
  loading.value = true
  try {
    const res: any = await previewTable(selectedTable.value, page.value, pageSize)
    rows.value = res.rows || []
    total.value = res.total || 0
  } finally {
    loading.value = false
  }
}

function onTableChange() {
  page.value = 1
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
