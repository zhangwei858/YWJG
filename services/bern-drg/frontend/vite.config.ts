import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

// Vite 配置：bern-drg 前端，开发服务器代理到 bern-drg 后端 8006
export default defineConfig({
  plugins: [vue()],
  // 部署子路径：生产统一网关下构建时传 VITE_BASE=/drg/（默认 '/' 适用开发/独立部署）
  base: process.env.VITE_BASE || '/',
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  server: {
    port: 3006,
    host: '0.0.0.0',
    proxy: {
      // 指标报表三页已迁入 bern-drg 本服务后端（/api/v1/drg/indicator-reports/*），
      // 不再跨服务调用 quota:8003，原专用代理已删除防误导
      '/api': {
        target: 'http://localhost:8006',
        changeOrigin: true,
      },
    },
  },
})
