<template>
  <div class="sidebar-wrapper">
    <div class="logo">
      <el-icon size="22" color="#818cf8"><Connection /></el-icon>
      <span v-show="!collapsed" class="logo-text">数据集成平台</span>
    </div>
    <el-menu
      :default-active="route.path"
      :collapse="collapsed"
      background-color="transparent"
      text-color="rgba(199,210,254,0.75)"
      active-text-color="#c7d2fe"
      :collapse-transition="false"
      @select="handleSelect"
      class="sidebar-menu"
    >
      <el-menu-item index="/connections" v-if="auth.hasPerm('df:monitor:read')">
        <el-icon><Connection /></el-icon>
        <template #title>源库连接</template>
      </el-menu-item>
      <el-menu-item index="/views" v-if="auth.hasPerm('df:monitor:read')">
        <el-icon><List /></el-icon>
        <template #title>视图清单</template>
      </el-menu-item>
      <el-menu-item index="/views/mapping" v-if="auth.hasPerm('df:monitor:read')" class="hidden-menu-item">
        <el-icon><Switch /></el-icon>
        <template #title>映射配置</template>
      </el-menu-item>
      <el-menu-item index="/tasks" v-if="auth.hasPerm('df:monitor:read')">
        <el-icon><Timer /></el-icon>
        <template #title>跑批调度中心</template>
      </el-menu-item>
      <el-menu-item index="/batches" v-if="auth.hasPerm('df:monitor:read')">
        <el-icon><Monitor /></el-icon>
        <template #title>运行监控</template>
      </el-menu-item>
      <el-menu-item index="/preview" v-if="auth.hasPerm('df:monitor:read')">
        <el-icon><View /></el-icon>
        <template #title>数据预览</template>
      </el-menu-item>
      <el-menu-item index="/imports" v-if="auth.hasPerm('df:import:write')">
        <el-icon><Upload /></el-icon>
        <template #title>文件导入</template>
      </el-menu-item>
    </el-menu>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'
import {
  Connection, List, Switch, Timer, Monitor, View, Upload,
} from '@element-plus/icons-vue'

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
/* 映射配置为详情页入口，不在菜单常驻 */
.hidden-menu-item { display: none !important; }
</style>
