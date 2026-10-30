<template>
  <div class="sidebar-wrapper">
    <div class="logo">
      <el-icon size="22" color="#818cf8"><FirstAidKit /></el-icon>
      <span v-show="!collapsed" class="logo-text">医务监管系统</span>
    </div>
    <el-menu
      :default-active="activeMenu"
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
      <!-- 医疗质量与安全 -->
      <el-sub-menu index="quality-safety">
        <template #title>
          <el-icon><TrendCharts /></el-icon>
          <span>医疗质量与安全</span>
        </template>
        <el-menu-item index="/medical-quality/ward-rounds" v-if="auth.hasPerm('ward_round:read')">三级查房</el-menu-item>
        <el-menu-item index="/medical-quality/drug-usage" v-if="auth.hasPerm('drug_usage:read')">合理用药</el-menu-item>
        <el-menu-item index="/medical-quality/mdt" v-if="auth.hasPerm('mdt:read')">MDT会诊</el-menu-item>
        <el-menu-item index="/medical-quality/new-tech" v-if="auth.hasPerm('new_tech:read')">新技术准入</el-menu-item>
        <el-menu-item index="/medical-quality/incidents" v-if="auth.hasPerm('incident:read')">不良事件</el-menu-item>
        <el-menu-item index="/medical-quality/complaints" v-if="auth.hasPerm('t_admin_complaint:read')">医疗纠纷</el-menu-item>
      </el-sub-menu>

      <!-- 风险风控预警 -->
      <el-sub-menu index="risk-warning">
        <template #title>
          <el-icon><Warning /></el-icon>
          <span>风险风控预警</span>
        </template>
        <el-menu-item index="/medical-quality/risks/rules" v-if="auth.hasPerm('risk:read')">预警规则</el-menu-item>
        <el-menu-item index="/medical-quality/risks/alerts" v-if="auth.hasPerm('risk:read')">预警记录</el-menu-item>
      </el-sub-menu>
    </el-menu>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'
import { FirstAidKit, TrendCharts, Warning } from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const userStore = useUserStore()
const collapsed = computed(() => userStore.sidebarCollapsed)
// 菜单分组默认全部展开
const openKeys = ref<string[]>(['quality-safety', 'risk-warning'])

// 菜单项 index 清单（与模板 el-menu-item 一致）
const menuIndexes = [
  '/medical-quality/ward-rounds',
  '/medical-quality/drug-usage',
  '/medical-quality/mdt',
  '/medical-quality/new-tech',
  '/medical-quality/incidents',
  '/medical-quality/complaints',
  '/medical-quality/risks/rules',
  '/medical-quality/risks/alerts',
]

// 当前激活菜单：path 精确或最长前缀匹配，hidden 申请/详情路由激活时高亮父级菜单项
const activeMenu = computed(() => {
  const path = route.path
  return (
    menuIndexes
      .filter((idx) => path === idx || path.startsWith(`${idx}/`))
      .sort((a, b) => b.length - a.length)[0] || path
  )
})

function handleSelect(index: string) { router.push(index) }
function handleOpen() {}
function handleClose() {}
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
:deep(.el-menu-item), :deep(.el-sub-menu__title) {
  height: 44px !important; line-height: 44px !important;
  margin: 2px 8px !important; border-radius: 0 8px 8px 0 !important;
  font-size: 14px !important; font-weight: 500 !important;
  color: rgba(199,210,254,0.75) !important;
}
:deep(.el-menu-item .el-icon), :deep(.el-sub-menu__title .el-icon) {
  color: rgba(199,210,254,0.75) !important; font-size: 16px !important;
}
:deep(.el-menu-item:hover), :deep(.el-sub-menu__title:hover) {
  background: rgba(99,102,241,0.08) !important; color: #c7d2fe !important;
}
:deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(99,102,241,0.30), rgba(99,102,241,0.05)) !important;
  border-left: 3px solid #818cf8 !important; color: #fff !important;
  box-shadow: 0 0 12px rgba(99,102,241,0.15) !important; font-weight: 600 !important;
}
:deep(.el-menu-item.is-active .el-icon) { color: #818cf8 !important; }
:deep(.el-menu--inline) { background-color: rgba(15,12,60,0.4) !important; }
:deep(.el-menu--inline .el-menu-item) {
  height: 38px !important; line-height: 38px !important;
  font-size: 13px !important; color: rgba(199,210,254,0.6) !important;
}
</style>
