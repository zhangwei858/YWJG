<template>
  <div class="not-found flex-center">
    <div class="text-center">
      <h1 class="code">404</h1>
      <p class="desc">页面不存在或已被移除</p>
      <el-button type="primary" @click="router.push('/')">返回首页</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'

const router = useRouter()
</script>

<style scoped>
.not-found {
  height: 100vh;
  background: var(--bg-page);
}
.code {
  font-size: 96px;
  font-weight: 700;
  color: var(--primary);
  opacity: 0.85;
}
.desc {
  color: var(--text-secondary);
  margin: 8px 0 24px;
}
</style>
