<template>
  <div class="sidebar-wrapper">
    <div class="logo">
      <el-icon size="22" color="#818cf8"><DataAnalysis /></el-icon>
      <span v-show="!collapsed" class="logo-text">医务监管系统</span>
    </div>
    <el-menu
      :default-active="route.path"
      :collapse="collapsed"
      background-color="transparent"
      text-color="rgba(199,210,254,0.75)"
      active-text-color="#c7d2fe"
      :collapse-transition="false"
      :default-openeds="['/excel-reports']"
      @select="handleSelect"
      class="sidebar-menu"
    >
      <el-menu-item index="/quality-dashboard">
        <el-icon><TrendCharts /></el-icon>
        <template #title>质量分析看板</template>
      </el-menu-item>
      <el-menu-item index="/drg-query" v-if="auth.hasPerm('drg:read')">
        <el-icon><DataAnalysis /></el-icon>
        <template #title>DRG入组统计</template>
      </el-menu-item>
      <el-menu-item index="/groups/analysis" v-if="auth.hasPerm('drg:read')">
        <el-icon><PieChart /></el-icon>
        <template #title>病组分析</template>
      </el-menu-item>
      <el-menu-item index="/anomalies" v-if="auth.hasPerm('drg:read')">
        <el-icon><CircleClose /></el-icon>
        <template #title>入组异常</template>
      </el-menu-item>
      <el-menu-item index="/indicator-reports/drg-structure">
        <el-icon><DataBoard /></el-icon>
        <template #title>疾病结构DRG</template>
      </el-menu-item>
      <el-sub-menu index="/excel-reports">
        <template #title>
          <el-icon><Tickets /></el-icon>
          <span>病案分析报表</span>
        </template>
        <el-menu-item index="/excel-reports/physician-capability" v-if="auth.hasPerm('drg:read')">
          <el-icon><User /></el-icon>
          <template #title>医师服务能力分析</template>
        </el-menu-item>
        <el-menu-item index="/excel-reports/medical-safety" v-if="auth.hasPerm('drg:read')">
          <el-icon><Warning /></el-icon>
          <template #title>医疗安全指标</template>
        </el-menu-item>
        <el-menu-item index="/excel-reports/medical-quality" v-if="auth.hasPerm('drg:read')">
          <el-icon><Histogram /></el-icon>
          <template #title>医疗质量</template>
        </el-menu-item>
        <el-menu-item index="/excel-reports/single-disease" v-if="auth.hasPerm('drg:read')">
          <el-icon><Collection /></el-icon>
          <template #title>单病种(术中)质量</template>
        </el-menu-item>
        <el-menu-item index="/excel-reports/surgery-analysis" v-if="auth.hasPerm('drg:read')">
          <el-icon><Scissor /></el-icon>
          <template #title>手术分析</template>
        </el-menu-item>
      </el-sub-menu>
      <el-menu-item index="/tools/drg2-vs-drg3" v-if="auth.hasPerm('drg:read')">
        <el-icon><Switch /></el-icon>
        <template #title>DRG2 VS DRG3</template>
      </el-menu-item>
    </el-menu>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'
import { DataAnalysis, TrendCharts, CircleClose, PieChart, DataBoard, Tickets, User, Warning, Histogram, Collection, Scissor, Switch } from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const userStore = useUserStore()
const collapsed = computed(() => userStore.sidebarCollapsed)

function handleSelect(index: string) { router.push(index) }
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
:deep(.el-menu) { background-color: transparent !important; border: none !important; }
:deep(.el-menu-item) {
  height: 44px !important; line-height: 44px !important;
  margin: 2px 8px !important; border-radius: 0 8px 8px 0 !important;
  font-size: 14px !important; font-weight: 500 !important;
  color: rgba(199,210,254,0.75) !important;
}
:deep(.el-menu-item .el-icon) {
  color: rgba(199,210,254,0.75) !important; font-size: 16px !important;
}
:deep(.el-menu-item:hover) { background: rgba(99,102,241,0.08) !important; color: #c7d2fe !important; }
:deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(99,102,241,0.30), rgba(99,102,241,0.05)) !important;
  border-left: 3px solid #818cf8 !important; color: #fff !important;
  box-shadow: 0 0 12px rgba(99,102,241,0.15) !important; font-weight: 600 !important;
}
:deep(.el-menu-item.is-active .el-icon) { color: #818cf8 !important; }
</style>
