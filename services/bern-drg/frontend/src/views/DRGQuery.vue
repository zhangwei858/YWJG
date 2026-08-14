<template>
  <div class="drg-query">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>DRG 查询</span>
          <div class="header-actions">
            <el-input
              v-model="searchQuery"
              placeholder="搜索病案号/患者姓名"
              clearable
              style="width: 220px"
              @keyup.enter="loadData"
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <el-date-picker
              v-model="dateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="入院日期"
              end-placeholder="出院日期"
              size="small"
              style="width: 240px"
            />
            <el-button type="primary" size="small" @click="loadData">查询</el-button>
            <el-button size="small" @click="resetQuery">重置</el-button>
          </div>
        </div>
      </template>

      <!-- 统计概览 -->
      <el-row :gutter="12" class="mt-2">
        <el-col :span="6" v-for="stat in overviewStats" :key="stat.label">
          <el-card shadow="hover" class="stat-mini-card">
            <div class="stat-mini-label">{{ stat.label }}</div>
            <div class="stat-mini-value">{{ stat.value }}</div>
          </el-card>
        </el-col>
      </el-row>
    </el-card>

    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>DRG 明细列表</span>
          <el-button type="primary" size="small" :icon="Download">导出</el-button>
        </div>
      </template>
      <el-table :data="tableData" stripe v-loading="loading" size="small" style="width: 100%">
        <el-table-column prop="case_no" label="病案号" width="130" />
        <el-table-column prop="patient_name" label="患者姓名" width="100" />
        <el-table-column prop="gender" label="性别" width="60" align="center" />
        <el-table-column prop="age" label="年龄" width="60" align="center" />
        <el-table-column prop="dept_name" label="科室" width="120" />
        <el-table-column prop="admit_date" label="入院日期" width="110" />
        <el-table-column prop="discharge_date" label="出院日期" width="110" />
        <el-table-column prop="drg_code" label="DRG编码" width="120" />
        <el-table-column prop="drg_name" label="DRG名称" min-width="160" show-overflow-tooltip />
        <el-table-column prop="weight" label="权重" width="80" align="right">
          <template #default="{ row }">
            <span :class="row.weight >= 2 ? 'weight-high' : ''">{{ row.weight }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="cost" label="总费用(元)" width="110" align="right">
          <template #default="{ row }">
            {{ row.cost?.toLocaleString() }}
          </template>
        </el-table-column>
        <el-table-column prop="length_of_stay" label="住院天数" width="90" align="center" />
        <el-table-column label="费用比值" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="row.cost_index > 1.2 ? 'danger' : row.cost_index < 0.8 ? 'success' : 'info'" size="small">
              {{ row.cost_index?.toFixed(2) }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        class="mt-3"
        v-model:current-page="page"
        :page-size="pageSize"
        :total="total"
        small
        layout="total, prev, pager, next"
        @current-change="loadData"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const searchQuery = ref('')
const dateRange = ref<[string, string] | null>(null)
const loading = ref(false)
const page = ref(1)
const pageSize = ref(10)
const total = ref(0)

// 表格数据
const tableData = ref<any[]>([])

function resetQuery() {
  searchQuery.value = ''
  dateRange.value = null
  page.value = 1
  loadData()
}

async function loadData() {
  loading.value = true
  try {
    const res: any = await getDrgStats({ page: page.value, page_size: pageSize.value, keyword: searchQuery.value })
    tableData.value = (res?.items || []) as any[]
    total.value = res?.total || 0
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadData()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.header-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}
.stat-mini-card {
  cursor: default;
  text-align: center;
  padding: 12px;
}
.stat-mini-label {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 4px;
}
.stat-mini-value {
  font-size: 22px;
  font-weight: 700;
  color: #1A73E8;
}
.weight-high {
  color: #FF4D4F;
  font-weight: 600;
}
</style>
