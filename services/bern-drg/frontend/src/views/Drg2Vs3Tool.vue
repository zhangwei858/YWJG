<template>
  <div class="drg2-vs-drg3-tool">
    <iframe
      :src="toolUrl"
      class="tool-iframe"
      title="CHS-DRG 2.0 vs 3.0 MCC/CC 查询工具"
      sandbox="allow-scripts allow-same-origin"
    ></iframe>
  </div>
</template>

<script setup lang="ts">
/**
 * DRG2 VS DRG3 小工具（CHS-DRG 2.0 → 3.0 MCC/CC 变化查询）
 * 以 iframe 方式内嵌 public/tools/drg2-vs-drg3.html 静态工具页：
 * 该工具自带全部数据（约 2.3MB 内嵌 JSON）与交互逻辑，独立于后端运行。
 */
const toolUrl = `${import.meta.env.BASE_URL}tools/drg2-vs-drg3.html`
</script>

<style scoped>
.drg2-vs-drg3-tool {
  width: 100%;
  height: calc(100vh - 84px);
  min-height: 600px;
  background: var(--el-bg-color, #fff);
  border-radius: 8px;
  overflow: hidden;
}
.tool-iframe {
  width: 100%;
  height: 100%;
  border: none;
  display: block;
}
</style>
