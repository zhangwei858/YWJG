import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

// Vite 配置：cooperation-main 前端，开发服务器代理到 cooperation-main 后端 8001
export default defineConfig({
  plugins: [vue()],
  // 部署子路径：门户部署在网关根路径（'/'），保留 VITE_BASE 以备反代前缀场景
  base: process.env.VITE_BASE || '/',
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  server: {
    port: 3001,
    host: '0.0.0.0',
    proxy: {
      '/api': {
        target: 'http://localhost:8001',
        changeOrigin: true,
      },
    },
  },
})
