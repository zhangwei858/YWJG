<template>
  <div class="risk-alerts">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>风险预警记录</span>
          <el-button :icon="Refresh" @click="loadList">刷新</el-button>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="规则">
          <el-select v-model="filter.rule_id" placeholder="全部规则" clearable style="width:160px">
            <el-option v-for="r in rules" :key="r.id" :label="r.rule_name" :value="r.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="级别">
          <el-select v-model="filter.alert_level" placeholder="全部级别" clearable style="width:120px">
            <el-option label="低" :value="1" />
            <el-option label="中" :value="2" />
            <el-option label="高" :value="3" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filter.status" placeholder="全部状态" clearable style="width:120px">
            <el-option label="待处理" :value="0" />
            <el-option label="已处理" :value="1" />
            <el-option label="已忽略" :value="2" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="rule_name" label="规则名称" min-width="160" />
        <el-table-column prop="alert_level_name" label="级别" width="90">
          <template #default="{ row }">
            <el-tag :type="levelTagType(row.alert_level)" size="small">{{ row.alert_level_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="alert_message" label="预警内容" min-width="240" show-overflow-tooltip />
        <el-table-column prop="status_name" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="triggered_by_name" label="触发人" width="100" />
        <el-table-column prop="handled_by_name" label="处理人" width="100" />
        <el-table-column prop="created_at" label="触发时间" width="170" />
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status !== 1" size="small" type="primary" link @click="openHandle(row)">处理</el-button>
            <span v-else class="handled-text">已处理</span>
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

    <!-- 处理弹窗 -->
    <el-dialog v-model="handleVisible" title="处理预警" width="480px" destroy-on-close>
      <el-form label-width="80px">
        <el-form-item label="规则名称">
          <span>{{ currentRow?.rule_name }}</span>
        </el-form-item>
        <el-form-item label="预警内容">
          <span class="alert-msg">{{ currentRow?.alert_message }}</span>
        </el-form-item>
        <el-form-item label="处理备注">
          <el-input v-model="handleForm.handle_note" type="textarea" :rows="4" placeholder="请填写处理说明" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="handleVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="onSubmitHandle">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, type FormInstance } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import {
  getRiskAlerts,
  handleRiskAlert,
  getRiskRules,
  type RiskAlert,
  type RiskRule,
} from '@/api/risk'

const list = ref<RiskAlert[]>([])
const rules = ref<RiskRule[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1,
  page_size: 10,
  rule_id: undefined as number | undefined,
  alert_level: undefined as number | undefined,
  status: undefined as number | undefined,
})

const handleVisible = ref(false)
const currentRow = ref<RiskAlert | null>(null)
const handleForm = reactive({ handle_note: '' })
const submitting = ref(false)

function levelTagType(level: number) {
  return ({ 1: 'info', 2: 'warning', 3: 'danger' } as const)[level] || 'info'
}
function statusTagType(status: number) {
  return ({ 0: 'warning', 1: 'success', 2: 'info' } as const)[status] || 'info'
}

async function loadRules() {
  try {
    const res: any = await getRiskRules({ page: 1, page_size: 200 })
    rules.value = res?.items || []
  } catch {
    // 规则列表加载失败不影响主流程
  }
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getRiskAlerts({
      page: filter.page,
      page_size: filter.page_size,
      rule_id: filter.rule_id,
      alert_level: filter.alert_level,
      status: filter.status,
    })
    list.value = res?.items || []
    total.value = res?.total || 0
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

function onSearch() {
  filter.page = 1
  loadList()
}

function onReset() {
  filter.rule_id = undefined
  filter.alert_level = undefined
  filter.status = undefined
  filter.page = 1
  loadList()
}

function openHandle(row: RiskAlert) {
  currentRow.value = row
  handleForm.handle_note = ''
  handleVisible.value = true
}

async function onSubmitHandle() {
  if (!currentRow.value) return
  submitting.value = true
  try {
    await handleRiskAlert(currentRow.value.id, { handle_note: handleForm.handle_note })
    ElMessage.success('处理成功')
    handleVisible.value = false
    loadList()
  } catch (e: any) {
    ElMessage.error(e.message || '处理失败')
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  loadRules()
  loadList()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filter-form {
  margin-bottom: 12px;
}
.mt-4 {
  margin-top: 16px;
  justify-content: flex-end;
}
.handled-text {
  color: #67c23a;
  font-size: 12px;
}
.alert-msg {
  font-size: 13px;
  color: #e6a23c;
  word-break: break-all;
}
</style>
