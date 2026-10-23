<template>
  <div class="page-container">
    <!-- 基本信息 + 三键配置 -->
    <el-card shadow="never" class="page-card mb-md">
      <template #header>
        <div class="flex-between">
          <div>
            <span class="card-title mono">{{ detail?.view.view_code || '...' }}</span>
            <span class="text-secondary" style="margin-left: 12px">{{ detail?.view.view_name }}</span>
            <el-tag v-if="detail" size="small" :type="statusTag(detail.view.status)" style="margin-left: 12px">
              {{ statusName(detail.view.status) }}
            </el-tag>
          </div>
          <div>
            <el-button @click="router.back()">返回</el-button>
            <el-button
              v-if="auth.hasPerm('df:view:write')"
              type="primary"
              :loading="savingBase"
              @click="saveBase"
            >保存配置</el-button>
          </div>
        </div>
      </template>

      <el-form :model="baseForm" label-width="120px" v-loading="loading">
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="源连接">
              <el-select v-model="baseForm.source_conn_id" placeholder="选择源库连接" clearable style="width: 100%">
                <el-option
                  v-for="c in connections"
                  :key="c.id"
                  :label="`${c.conn_name}（${c.db_type}）`"
                  :value="c.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="源对象名">
              <el-input v-model="baseForm.source_object" placeholder="如 CMS_V_BA_INDEX" class="mono" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="同步方式">
              <el-select v-model="baseForm.sync_mode" style="width: 100%">
                <el-option label="增量（水位）" value="incremental" />
                <el-option label="全量覆盖" value="full" />
                <el-option label="整组刷新" value="group_refresh" />
                <el-option label="文件导入" value="file_import" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="唯一键">
              <el-input v-model="baseForm.uniq_field" placeholder="如 BAH" class="mono" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="关联键">
              <el-input v-model="baseForm.relation_field" placeholder="如 BAH（子表关联）" class="mono" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="水位字段">
              <el-input v-model="baseForm.watermark_field" placeholder="如 UPDATE_DATE" class="mono" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="状态">
              <el-select v-model="baseForm.status" style="width: 100%">
                <el-option label="草稿" value="draft" />
                <el-option label="映射中" value="mapping" />
                <el-option label="试跑通过" value="tested" />
                <el-option label="上线" value="live" />
                <el-option label="暂停" value="paused" />
                <el-option label="异常" value="error" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="16">
            <el-form-item label="备注">
              <el-input v-model="baseForm.remark" maxlength="500" show-word-limit />
            </el-form-item>
          </el-col>
        </el-row>
        <el-descriptions :column="3" border size="small" v-if="detail">
          <el-descriptions-item label="目标表">
            <span class="mono">datafront.{{ detail.view.target_table }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="当前水位">
            <span class="mono">{{ detail.watermark?.watermark_value || '-' }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="水位更新时间">
            {{ detail.watermark?.watermark_at || '-' }}
          </el-descriptions-item>
        </el-descriptions>
      </el-form>
    </el-card>

    <!-- 字段映射（TEMP 同名直通） -->
    <el-card shadow="never" class="page-card">
      <template #header>
        <div class="flex-between">
          <span class="card-title">字段映射（{{ fields.length }} 列）</span>
          <div v-if="auth.hasPerm('df:view:write')">
            <el-button
              type="warning"
              :loading="discovering"
              @click="onDiscover"
            >元数据发现（TEMP 同名直通）</el-button>
            <el-button
              :loading="previewing"
              :disabled="!baseForm.source_conn_id"
              @click="onPreviewRun"
            >试跑前 100 行</el-button>
            <el-button
              :loading="generating"
              :disabled="!fields.length"
              @click="onGenerateDdl"
            >生成 DDL（TEMP）</el-button>
            <el-button
              type="primary"
              :loading="savingFields"
              :disabled="!fields.length"
              @click="saveFields"
            >保存映射</el-button>
          </div>
        </div>
      </template>

      <el-alert
        class="mb-md"
        type="info"
        :closable="false"
        show-icon
        title="TEMP：元数据发现只把尚未映射的源字段按同名直通追加，已有人工映射原样保留；目标列不存在于 ods 表的源字段会列入待人工处理清单，不会静默写入。DDL 仅生成草稿登记审计，落库必须走 Migration Runner。"
      />

      <el-table :data="fields" v-loading="loading" stripe max-height="520" size="small">
        <el-table-column prop="seq" label="#" width="55" align="center" />
        <el-table-column prop="source_field" label="源字段" min-width="150">
          <template #default="{ row }">
            <span class="mono">{{ row.source_field }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="source_type_raw" label="源类型" min-width="120">
          <template #default="{ row }">
            <span class="mono text-secondary">{{ row.source_type_raw || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="目标列" min-width="150">
          <template #default="{ row }">
            <el-input v-model="row.target_column" size="small" class="mono" />
          </template>
        </el-table-column>
        <el-table-column label="转换" width="130">
          <template #default="{ row }">
            <el-select v-model="row.transform_type" size="small">
              <el-option label="直通" value="direct" />
              <el-option label="裁剪" value="trim" />
              <el-option label="大写" value="upper" />
              <el-option label="小写" value="lower" />
              <el-option label="字典映射" value="dict" />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="必填" width="60" align="center">
          <template #default="{ row }">
            <el-checkbox v-model="row.required_yn" :true-value="1" :false-value="0" />
          </template>
        </el-table-column>
        <el-table-column label="主键" width="60" align="center">
          <template #default="{ row }">
            <el-checkbox v-model="row.pk_yn" :true-value="1" :false-value="0" />
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 试跑结果弹窗 -->
    <el-dialog v-model="previewVisible" title="试跑结果（只读）" width="960px" destroy-on-close>
      <div v-if="previewData" class="mb-md text-secondary">
        取样 {{ previewData.total }} 行，展示前 {{ previewData.rows.length }} 行，耗时 {{ previewData.elapsed_ms }}ms
      </div>
      <div v-if="nullRateText" class="mb-md text-secondary" style="font-size: 12px; line-height: 1.6">
        空值率：{{ nullRateText }}
      </div>
      <el-table :data="previewData?.rows || []" stripe size="small" max-height="480">
        <el-table-column
          v-for="col in previewCols"
          :key="col"
          :prop="col"
          :label="col"
          min-width="120"
          show-overflow-tooltip
        >
          <template #default="{ row }">
            <span class="mono">{{ row[col] ?? '-' }}</span>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>

    <!-- DDL 弹窗 -->
    <el-dialog v-model="ddlVisible" title="ods 建表 DDL 草稿（TEMP）" width="880px" destroy-on-close>
      <el-alert
        class="mb-md"
        type="warning"
        :closable="false"
        show-icon
        title="禁止直接在库上执行：请落成 V{n+1}__xxx.sql 走 Migration Runner。"
      />
      <el-descriptions v-if="ddl" :column="1" border size="small" class="mb-md">
        <el-descriptions-item label="唯一键">
          <span class="mono">{{ ddl.unique_key.length ? ddl.unique_key.join(', ') : '（本表无唯一键）' }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="唯一键来源">
          {{ ddl.unique_key_source || '-' }}
          <el-tag
            v-if="ddl.existing_unique_key.length"
            size="small"
            :type="ddl.matches_existing ? 'success' : 'danger'"
            style="margin-left: 8px"
          >
            {{ ddl.matches_existing ? '与现表唯一键一致' : `与现表唯一键不一致（现表：${ddl.existing_unique_key.join(', ')}）` }}
          </el-tag>
          <el-tag v-else size="small" type="info" style="margin-left: 8px">现表无唯一键可比对</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="审计登记">
          {{ ddl.deduped
            ? '与已登记的历史 DDL 逐字相同，本次未重复入账'
            : '已作为新记录登记 df_ddl_history' }}
          <span class="mono text-secondary" style="margin-left: 8px">{{ ddl.ddl_hash.slice(0, 12) }}</span>
        </el-descriptions-item>
      </el-descriptions>
      <pre class="ddl-pre mono">{{ ddl?.ddl }}</pre>

      <!-- DF-033：df_ddl_history 改前只写不读，登记等于丢进黑洞 -->
      <div class="flex-between" style="margin-top: 16px">
        <span class="card-title">DDL 生成历史（共 {{ ddlHistoryTotal }} 条）</span>
      </div>
      <el-table :data="ddlHistory" v-loading="loadingHistory" size="small" max-height="220">
        <el-table-column label="生成时间" width="150">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="指纹" width="120">
          <template #default="{ row }">
            <span class="mono" :class="{ 'text-secondary': row.ddl_hash !== ddl?.ddl_hash }">
              {{ row.ddl_hash.slice(0, 12) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="row.status === 'applied' ? 'success' : 'info'">
              {{ ddlStatusName(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="迁移文件" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.migration_file" class="mono">{{ row.migration_file }}</span>
            <span v-else class="text-secondary">未落迁移</span>
          </template>
        </el-table-column>
        <el-table-column label="落库时间" width="150">
          <template #default="{ row }">{{ row.applied_at ? fmt(row.applied_at) : '-' }}</template>
        </el-table-column>
      </el-table>

      <template #footer>
        <el-button @click="ddlVisible = false">关闭</el-button>
        <el-button type="primary" @click="copyDdl">复制 DDL</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import dayjs from 'dayjs'
import {
  getView, updateView, discoverFields, replaceViewFields, previewRun, generateDdl,
  listDdlHistory,
  type ViewDetail, type FieldMap, type PreviewResult, type DdlResult, type DdlHistoryRow,
} from '@/api/views'
import { listConnections, type SourceConnection } from '@/api/connections'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const viewId = Number(route.params.id)

const loading = ref(false)
const detail = ref<ViewDetail | null>(null)
const connections = ref<SourceConnection[]>([])
const fields = ref<FieldMap[]>([])

const baseForm = reactive({
  source_conn_id: null as number | null,
  source_object: '',
  sync_mode: 'incremental',
  uniq_field: '',
  relation_field: '',
  watermark_field: '',
  status: 'draft',
  remark: '',
})

const savingBase = ref(false)
const savingFields = ref(false)
const discovering = ref(false)
const previewing = ref(false)
const generating = ref(false)

const previewVisible = ref(false)
const previewData = ref<PreviewResult | null>(null)
const previewCols = computed<string[]>(() => {
  if (previewData.value?.columns.length) return previewData.value.columns
  const rows = previewData.value?.rows || []
  return rows.length ? Object.keys(rows[0]) : []
})
/** 只列有空值的列，全清的列不占版面 */
const nullRateText = computed(() => {
  const rates = previewData.value?.null_rate || {}
  const hits = Object.entries(rates).filter(([, v]) => v > 0)
  if (!hits.length) return ''
  return hits.map(([c, v]) => `${c} ${(v * 100).toFixed(1)}%`).join('｜')
})

const ddlVisible = ref(false)
const ddl = ref<DdlResult | null>(null)
const ddlHistory = ref<DdlHistoryRow[]>([])
const ddlHistoryTotal = ref(0)
const loadingHistory = ref(false)

function fmt(t: string | null | undefined): string {
  return t ? dayjs(t).format('MM-DD HH:mm') : '-'
}

async function load() {
  loading.value = true
  try {
    connections.value = (await listConnections()).items
    detail.value = await getView(viewId)
    const v = detail.value!.view
    Object.assign(baseForm, {
      source_conn_id: v.source_conn_id ?? null,
      source_object: v.source_object || '',
      sync_mode: v.sync_mode,
      uniq_field: v.uniq_field || '',
      relation_field: v.relation_field || '',
      watermark_field: v.watermark_field || '',
      status: v.status,
      remark: v.remark || '',
    })
    fields.value = detail.value!.fields.map(f => ({ ...f }))
  } finally {
    loading.value = false
  }
}

async function saveBase() {
  savingBase.value = true
  try {
    await updateView(viewId, {
      source_conn_id: baseForm.source_conn_id,
      source_object: baseForm.source_object,
      sync_mode: baseForm.sync_mode,
      uniq_field: baseForm.uniq_field || undefined,
      relation_field: baseForm.relation_field || undefined,
      watermark_field: baseForm.watermark_field || undefined,
      status: baseForm.status,
      remark: baseForm.remark,
    })
    ElMessage.success('视图配置已保存')
    await load()
  } finally {
    savingBase.value = false
  }
}

async function onDiscover() {
  discovering.value = true
  try {
    const res = await discoverFields(viewId)
    ElMessage.success(
      `发现 ${res.fields.length} 列：新增直通 ${res.added.length} 列、保留人工映射 ${res.kept} 列，映射共 ${res.mapped} 列`)
    if (res.skipped.length) {
      ElMessage.warning(
        `${res.skipped.length} 列需人工处理：${res.skipped.map(s => s.source_field).join('、')}`)
    }
    await load()
  } finally {
    discovering.value = false
  }
}

async function saveFields() {
  savingFields.value = true
  try {
    await replaceViewFields(
      viewId,
      fields.value.map((f, i) => ({
        seq: i + 1,
        source_field: f.source_field,
        source_type_raw: f.source_type_raw,
        target_column: f.target_column,
        target_type: f.target_type,
        transform_type: f.transform_type,
        required_yn: f.required_yn,
        pk_yn: f.pk_yn,
        remark: f.remark,
      })),
    )
    ElMessage.success('字段映射已保存')
    await load()
  } finally {
    savingFields.value = false
  }
}

async function onPreviewRun() {
  previewing.value = true
  try {
    previewData.value = await previewRun(viewId, 100)
    previewVisible.value = true
  } finally {
    previewing.value = false
  }
}

async function onGenerateDdl() {
  generating.value = true
  try {
    ddl.value = await generateDdl(viewId)
    ddlVisible.value = true
    await loadDdlHistory()
  } finally {
    generating.value = false
  }
}

async function loadDdlHistory() {
  loadingHistory.value = true
  try {
    const res = await listDdlHistory(viewId, { page: 1, page_size: 20 })
    ddlHistory.value = res.items
    ddlHistoryTotal.value = res.total
  } finally {
    loadingHistory.value = false
  }
}

async function copyDdl() {
  try {
    await navigator.clipboard.writeText(ddl.value?.ddl || '')
    ElMessage.success('DDL 已复制到剪贴板')
  } catch {
    ElMessage.warning('复制失败，请手动选择复制')
  }
}

const STATUS_NAMES: Record<string, string> = {
  draft: '草稿', mapping: '映射中', tested: '试跑通过',
  live: '上线', paused: '暂停', error: '异常',
}
const STATUS_TAGS: Record<string, string> = {
  draft: 'info', mapping: 'primary', tested: 'success',
  live: 'success', paused: 'warning', error: 'danger',
}
function statusName(s: string) { return STATUS_NAMES[s] || s }
function statusTag(s: string) { return STATUS_TAGS[s] || 'info' }

const DDL_STATUS_NAMES: Record<string, string> = {
  generated: '草稿已生成', applied: '已落迁移',
}
function ddlStatusName(s: string) { return DDL_STATUS_NAMES[s] || s }

onMounted(load)
</script>

<style scoped>
.card-title {
  font-size: 15px;
  font-weight: 600;
}
.ddl-pre {
  background: #0f172a;
  color: #e2e8f0;
  padding: 16px;
  border-radius: 8px;
  max-height: 480px;
  overflow: auto;
  white-space: pre-wrap;
  word-break: break-all;
}
</style>
