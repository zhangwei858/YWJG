<template>
  <div class="medical-records-page">
    <!-- 筛选区 -->
    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <span class="filter-label">月份</span>
        <el-select v-model="monthKey" placeholder="全部月份" clearable style="width: 140px" @change="page=1; loadList()">
          <el-option v-for="m in months" :key="m" :label="m" :value="m" />
        </el-select>
        <span class="filter-label">科室</span>
        <el-select v-model="deptCode" placeholder="全部科室" clearable filterable style="width: 180px" @change="page=1; loadList()">
          <el-option v-for="d in deptList" :key="d.dept_code" :label="d.dept_name" :value="d.dept_code" />
        </el-select>
        <el-input v-model="keyword" placeholder="病案号/姓名/诊断名称" clearable style="width: 200px" @keyup.enter="page=1; loadList()" @clear="page=1; loadList()" />
        <span class="filter-label">手术</span>
        <el-select v-model="surgeryFilter" placeholder="全部" clearable style="width: 100px" @change="page=1; loadList()">
          <el-option label="有手术" :value="1" />
          <el-option label="无手术" :value="0" />
        </el-select>
        <span class="filter-label">离院方式</span>
        <el-select v-model="dischargeWay" placeholder="全部" clearable style="width: 120px" @change="page=1; loadList()">
          <el-option v-for="(label, code) in dischargeWays" :key="code" :label="label" :value="code" />
        </el-select>
        <span class="filter-label">住院日</span>
        <el-input-number v-model="minLos" :min="0" :precision="1" placeholder="最小" style="width: 90px" @change="page=1; loadList()" />
        <span>—</span>
        <el-input-number v-model="maxLos" :min="0" :precision="1" placeholder="最大" style="width: 90px" @change="page=1; loadList()" />
        <span class="filter-label">费用</span>
        <el-input-number v-model="minCost" :min="0" :precision="0" placeholder="最小" style="width: 100px" @change="page=1; loadList()" />
        <span>—</span>
        <el-input-number v-model="maxCost" :min="0" :precision="0" placeholder="最大" style="width: 100px" @change="page=1; loadList()" />
        <el-button type="primary" :icon="Search" @click="loadList">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
        <el-button type="success" :icon="Download" @click="handleExport">导出</el-button>
      </div>
    </el-card>

    <!-- 主表格 -->
    <el-card shadow="never" class="mt-md">
      <el-table v-loading="loading" :data="items" stripe border @row-click="openDetail" class="records-table">
        <el-table-column type="index" label="序号" width="55" :index="(p: number) => (page - 1) * pageSize + p + 1" />
        <el-table-column prop="patient_no" label="病案号" width="110" />
        <el-table-column prop="dept_name" label="科室" width="120" />
        <el-table-column prop="dx_name" label="主要诊断" min-width="180">
          <template #default="{ row }">
            <div class="dx-name">{{ row.dx_name || '-' }}</div>
            <div class="dx-code">{{ row.dx_code || '-' }}</div>
          </template>
        </el-table-column>
        <el-table-column prop="surgery_name" label="手术名称" min-width="150">
          <template #default="{ row }">{{ row.surgery_name || '-' }}</template>
        </el-table-column>
        <el-table-column prop="surgery_level" label="手术级别" width="80" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.surgery_level && row.surgery_level !== '-'" size="small">{{ row.surgery_level }}</el-tag>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="los_days" label="住院天数" width="90" align="right">
          <template #default="{ row }">{{ row.los_days ?? '-' }}</template>
        </el-table-column>
        <el-table-column prop="total_cost" label="总费用(元)" width="110" align="right">
          <template #default="{ row }">{{ row.total_cost ? row.total_cost.toLocaleString() : '-' }}</template>
        </el-table-column>
        <el-table-column prop="self_pay" label="自付(元)" width="100" align="right">
          <template #default="{ row }">{{ row.self_pay ? row.self_pay.toLocaleString() : '-' }}</template>
        </el-table-column>
        <el-table-column prop="discharge_way" label="离院方式" width="100" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.discharge_way === '5'" type="danger" size="small">死亡</el-tag>
            <span v-else>{{ dischargeWayLabel(row.discharge_way) || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="discharge_date" label="出院日期" width="110">
          <template #default="{ row }">{{ row.discharge_date || '-' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click.stop="openDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[15, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          background
          @size-change="loadList"
          @current-change="loadList"
        />
      </div>
    </el-card>

    <!-- 详情抽屉 -->
    <el-drawer v-model="drawerVisible" title="病案详情" size="600px">
      <div v-if="currentRecord" v-loading="detailLoading">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="病案号">{{ currentRecord.patient_no || '-' }}</el-descriptions-item>
          <el-descriptions-item label="就诊次数">{{ currentRecord.visit_count }}</el-descriptions-item>
          <el-descriptions-item label="科室">{{ currentRecord.dept_name }}</el-descriptions-item>
          <el-descriptions-item label="性别/年龄">{{ [currentRecord.gender, currentRecord.age].filter(Boolean).join(' / ') || '-' }}</el-descriptions-item>
          <el-descriptions-item label="主要诊断编码">{{ currentRecord.dx_code || '-' }}</el-descriptions-item>
          <el-descriptions-item label="主要诊断名称">{{ currentRecord.dx_name || '-' }}</el-descriptions-item>
          <el-descriptions-item label="手术名称">{{ currentRecord.surgery_name || '-' }}</el-descriptions-item>
          <el-descriptions-item label="手术级别">{{ currentRecord.surgery_level || '-' }}</el-descriptions-item>
          <el-descriptions-item label="住院天数">{{ currentRecord.los_days ?? '-' }} 天</el-descriptions-item>
          <el-descriptions-item label="总费用">{{ currentRecord.total_cost ? currentRecord.total_cost.toLocaleString() : '-' }} 元</el-descriptions-item>
          <el-descriptions-item label="自付金额">{{ currentRecord.self_pay ? currentRecord.self_pay.toLocaleString() : '-' }} 元</el-descriptions-item>
          <el-descriptions-item label="离院方式">{{ dischargeWayLabel(currentRecord.discharge_way) || '-' }}</el-descriptions-item>
          <el-descriptions-item label="出院日期">{{ currentRecord.discharge_date || '-' }}</el-descriptions-item>
          <el-descriptions-item label="付费方式">{{ payWayLabel(currentRecord.pay_way) || '-' }}</el-descriptions-item>
          <el-descriptions-item label="入院途径">{{ admissionWayLabel(currentRecord.admission_way) || '-' }}</el-descriptions-item>
          <el-descriptions-item label="病案质量" :span="2">{{ currentRecord.record_quality || '-' }}</el-descriptions-item>
        </el-descriptions>

        <div v-if="surgeryFilter === 1" class="mt-md">
          <div class="section-title">手术信息</div>
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="手术名称">{{ currentRecord.surgery_name }}</el-descriptions-item>
            <el-descriptions-item label="手术级别">{{ currentRecord.surgery_level }}</el-descriptions-item>
          </el-descriptions>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Download, Search } from '@element-plus/icons-vue'
import {
  getAnalyticsFilters,
  getMedicalRecords,
  exportMedicalRecords,
  type MedicalRecordItem,
} from '@/api/medicalAnalytics'
import { exportToCsv } from '@/utils/export'

// 字典映射
const DISCHARGE_WAY_MAP: Record<string, string> = {
  '1': '康复', '2': '未治', '3': '转院', '4': '非医嘱离院', '5': '死亡', '9': '其他',
}
const PAY_WAY_MAP: Record<string, string> = {
  '1': '城镇职工', '2': '城镇居民', '3': '新农合', '4': '贫困救助',
  '5': '商业保险', '6': '全公费', '7': '全自费', '8': '其他', '9': '其他社会保险',
}
const ADMISSION_WAY_MAP: Record<string, string> = {
  '1': '急诊', '2': '门诊', '3': '其他机构转入', '9': '其他',
}

function dischargeWayLabel(code: string): string {
  return DISCHARGE_WAY_MAP[code] || code || ''
}
function payWayLabel(code: string): string {
  return PAY_WAY_MAP[code] || code || ''
}
function admissionWayLabel(code: string): string {
  return ADMISSION_WAY_MAP[code] || code || ''
}

// 筛选状态
const months = ref<string[]>([])
const deptList = ref<Array<{ dept_code: string; dept_name: string }>>([])
const monthKey = ref('')
const deptCode = ref('')
const keyword = ref('')
const surgeryFilter = ref<number | null>(null)
const dischargeWay = ref('')
const minLos = ref<number | null>(null)
const maxLos = ref<number | null>(null)
const minCost = ref<number | null>(null)
const maxCost = ref<number | null>(null)
const page = ref(1)
const pageSize = ref(15)
const total = ref(0)
const loading = ref(false)
const items = ref<MedicalRecordItem[]>([])

const dischargeWays = DISCHARGE_WAY_MAP

function resetFilters() {
  monthKey.value = ''
  deptCode.value = ''
  keyword.value = ''
  surgeryFilter.value = null
  dischargeWay.value = ''
  minLos.value = null
  maxLos.value = null
  minCost.value = null
  maxCost.value = null
  page.value = 1
  loadList()
}

async function loadList() {
  loading.value = true
  try {
    const data = await getMedicalRecords({
      month_key: monthKey.value || undefined,
      dept_code: deptCode.value || undefined,
      keyword: keyword.value || undefined,
      has_surgery: surgeryFilter.value ?? undefined,
      discharge_way: dischargeWay.value || undefined,
      min_los: minLos.value ?? undefined,
      max_los: maxLos.value ?? undefined,
      min_cost: minCost.value ?? undefined,
      max_cost: maxCost.value ?? undefined,
      page: page.value,
      page_size: pageSize.value,
    })
    items.value = data.items
    total.value = data.total
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

async function handleExport() {
  try {
    const data = await exportMedicalRecords({
      month_key: monthKey.value || undefined,
      dept_code: deptCode.value || undefined,
      keyword: keyword.value || undefined,
      has_surgery: surgeryFilter.value ?? undefined,
      discharge_way: dischargeWay.value || undefined,
      min_los: minLos.value ?? undefined,
      max_los: maxLos.value ?? undefined,
      min_cost: minCost.value ?? undefined,
      max_cost: maxCost.value ?? undefined,
    })
    if (!data.length) {
      ElMessage.warning('当前筛选条件下没有可导出的记录')
      return
    }
    exportToCsv(
      `病案明细_${monthKey.value || '全年'}_${new Date().toISOString().slice(0, 10)}`,
      [
        { key: 'patient_no', label: '病案号' },
        { key: 'dept_name', label: '科室' },
        { key: 'dx_code', label: '主要诊断编码' },
        { key: 'dx_name', label: '主要诊断名称' },
        { key: 'surgery_name', label: '手术名称' },
        { key: 'surgery_level', label: '手术级别' },
        { key: 'los_days', label: '住院天数' },
        { key: 'total_cost', label: '总费用' },
        { key: 'self_pay', label: '自付金额' },
        { key: 'discharge_way', label: '离院方式' },
        { key: 'discharge_date', label: '出院日期' },
        { key: 'gender', label: '性别' },
        { key: 'age', label: '年龄' },
        { key: 'pay_way', label: '付费方式' },
        { key: 'admission_way', label: '入院途径' },
        { key: 'record_quality', label: '病案质量' },
      ],
      data as unknown as Array<Record<string, unknown>>,
    )
    ElMessage.success(`已导出 ${data.length} 条记录`)
  } catch (e) {
    // 拦截器只提示非 2xx；响应结构异常/CSV 生成本身失败必须在这里说出口，
    // 否则用户点了"导出"却什么都没拿到（原空 catch 就是这个静默面）
    ElMessage.error(`导出失败：${(e as Error)?.message || '未知错误'}`)
  }
}

// ---------- 详情抽屉 ----------
const drawerVisible = ref(false)
const detailLoading = ref(false)
const currentRecord = ref<MedicalRecordItem | null>(null)

function openDetail(row: MedicalRecordItem) {
  drawerVisible.value = true
  detailLoading.value = true
  currentRecord.value = row
  detailLoading.value = false
}

// ---------- 初始化 ----------
async function loadFilters() {
  const filters = await getAnalyticsFilters()
  months.value = filters.months
  deptList.value = filters.departments
}

onMounted(async () => {
  try {
    await loadFilters()
    await loadList()
  } catch {
    /* 拦截器已提示 */
  }
})
</script>

<style scoped>
.filter-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.filter-label {
  color: #606266;
  font-size: 13px;
}
.mt-md {
  margin-top: 14px;
}
.pager {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}
.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}
.records-table {
  cursor: pointer;
}
.dx-name {
  font-weight: 500;
  font-size: 13px;
}
.dx-code {
  color: #909399;
  font-size: 12px;
}
.text-muted {
  color: #c0c4cc;
}
</style>
