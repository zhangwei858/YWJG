<template>
  <div class="sidebar-wrapper">
    <div class="logo">
      <el-icon size="22" color="#818cf8"><TrendCharts /></el-icon>
      <span v-show="!collapsed" class="logo-text">医务监管系统</span>
    </div>
    <el-menu
      :default-active="route.path"
      :collapse="collapsed"
      background-color="transparent"
      text-color="rgba(199,210,254,0.75)"
      active-text-color="#c7d2fe"
      :collapse-transition="false"
      :default-openeds="openKeys"
      @select="handleSelect"
      @open="handleOpen"
      @close="handleClose"
      class="sidebar-menu"
    >
      <!-- 1. 运营决策与分析 -->
      <el-sub-menu index="analytics">
        <template #title>
          <el-icon><DataAnalysis /></el-icon>
          <span>运营决策与分析</span>
        </template>
        <el-menu-item index="/analytics/overview" v-if="auth.hasPerm('analytics')">监测总览</el-menu-item>
        <el-menu-item index="/metrics/trend" v-if="auth.hasPerm('metrics:read')">趋势分析</el-menu-item>
        <el-menu-item index="/analytics/dept" v-if="auth.hasPerm('analytics')">科室分析</el-menu-item>
        <el-menu-item index="/analytics/disease" v-if="auth.hasPerm('analytics')">DRG病组分析</el-menu-item>
      </el-sub-menu>

      <!-- 2. 医疗与病案质控 -->
      <el-sub-menu index="qc">
        <template #title>
          <el-icon><Reading /></el-icon>
          <span>医疗与病案质控</span>
        </template>
        <el-menu-item index="/analytics/quality" v-if="auth.hasPerm('analytics')">医疗质量</el-menu-item>
        <el-menu-item index="/analytics/single-disease" v-if="auth.hasPerm('analytics')">单病种质量</el-menu-item>
        <el-menu-item index="/homepage-qc" v-if="auth.hasPerm('homepage_qc:read')">病案首页质控</el-menu-item>
        <el-menu-item index="/record-qc" v-if="auth.hasPerm('record_qc:read')">病历内涵质控</el-menu-item>
        <el-menu-item index="/homepage-qc/defects" v-if="auth.hasPerm('homepage_qc:read')">缺陷分析</el-menu-item>
        <el-menu-item index="/record-qc/dimensions" v-if="auth.hasPerm('record_qc:read')">维度分析</el-menu-item>
        <el-menu-item index="/analytics/records" v-if="auth.hasPerm('analytics')">病案明细查询</el-menu-item>
      </el-sub-menu>

      <!-- 3. 绩效考核与评审 -->
      <el-sub-menu index="assessment">
        <template #title>
          <el-icon><Trophy /></el-icon>
          <span>绩效考核与评审</span>
        </template>
        <el-menu-item index="/accreditation/assessment-overview" v-if="auth.hasPerm('accreditation:read')">考核概览</el-menu-item>
        <el-menu-item index="/analytics/guokao" v-if="auth.hasPerm('analytics')">国考指标</el-menu-item>
        <el-menu-item index="/accreditation" v-if="auth.hasPerm('accreditation:read')">评审概览</el-menu-item>
        <el-menu-item index="/accreditation/indicators" v-if="auth.hasPerm('accreditation:read')">评审指标</el-menu-item>
      </el-sub-menu>

      <!-- 4. 指标体系管理 -->
      <el-sub-menu index="metrics">
        <template #title>
          <el-icon><Setting /></el-icon>
          <span>指标体系管理</span>
        </template>
        <el-menu-item index="/metrics/dashboard" v-if="auth.hasPerm('metrics:read')">指标看板</el-menu-item>
        <el-menu-item index="/accreditation/assessment-indicators" v-if="auth.hasPerm('accreditation:read')">指标详情</el-menu-item>
        <el-menu-item index="/metrics/config" v-if="auth.hasPerm('metrics:read')">指标配置</el-menu-item>
      </el-sub-menu>
    </el-menu>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'
import { TrendCharts, Reading, Trophy, DataBoard, DataAnalysis, Setting } from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const userStore = useUserStore()
const collapsed = computed(() => userStore.sidebarCollapsed)
const openKeys = ref<string[]>([])

function updateOpenKeys() {
  const path = route.path
  openKeys.value = []
  if (path.startsWith('/analytics') || path.startsWith('/metrics/trend')) openKeys.value.push('analytics')
  if (path.startsWith('/analytics/quality') || path.startsWith('/analytics/single-disease') || path.startsWith('/record-qc') || path.startsWith('/homepage-qc') || path.startsWith('/analytics/records')) openKeys.value.push('qc')
  if (path.startsWith('/accreditation/assessment') || path.startsWith('/analytics/guokao')) openKeys.value.push('assessment')
  if (path.startsWith('/metrics') || path.startsWith('/accreditation/assessment-indicators')) openKeys.value.push('metrics')
}

function handleSelect(index: string) { router.push(index) }
function handleOpen() { updateOpenKeys() }
function handleClose() { updateOpenKeys() }

watch(() => route.path, updateOpenKeys, { immediate: true })
</script>

<style scoped>
.sidebar-wrapper {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #1e1b4b 0%, #312e81 100%);
  position: relative;
  overflow: hidden;
}
.sidebar-wrapper::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 40%;
  background: radial-gradient(ellipse at 50% 0%, rgba(99,102,241,0.15), transparent 70%);
  pointer-events: none;
}
.logo {
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.5px;
  border-bottom: 1px solid rgba(129,140,248,0.10);
  flex-shrink: 0;
}
.sidebar-menu {
  flex: 1;
  overflow-y: auto;
  border: none;
  padding: 8px 0;
}
:deep(.el-menu) {
  background-color: transparent !important;
  border: none !important;
}
:deep(.el-menu-item), :deep(.el-sub-menu__title) {
  height: 44px !important;
  line-height: 44px !important;
  margin: 2px 8px !important;
  border-radius: 0 8px 8px 0 !important;
  font-size: 14px !important;
  font-weight: 500 !important;
  color: rgba(199,210,254,0.75) !important;
}
:deep(.el-menu-item .el-icon), :deep(.el-sub-menu__title .el-icon) {
  color: rgba(199,210,254,0.75) !important;
  font-size: 16px !important;
}
:deep(.el-menu-item:hover), :deep(.el-sub-menu__title:hover) {
  background: rgba(99,102,241,0.08) !important;
  color: #c7d2fe !important;
}
:deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(99,102,241,0.30), rgba(99,102,241,0.05)) !important;
  border-left: 3px solid #818cf8 !important;
  color: #fff !important;
  box-shadow: 0 0 12px rgba(99,102,241,0.15) !important;
  font-weight: 600 !important;
}
:deep(.el-menu-item.is-active .el-icon) {
  color: #818cf8 !important;
}
:deep(.el-menu--inline) {
  background-color: rgba(15,12,60,0.4) !important;
}
:deep(.el-menu--inline .el-menu-item) {
  height: 38px !important;
  line-height: 38px !important;
  font-size: 13px !important;
  color: rgba(199,210,254,0.6) !important;
}
</style>
