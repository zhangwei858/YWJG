import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'node:path'

// Vite 配置：administration 前端，开发服务器代理到 administration 后端 8004
export default defineConfig({
  plugins: [vue()],
  // 部署子路径：生产统一网关下构建时传 VITE_BASE=/admin/（默认 '/' 适用开发/独立部署）
  base: process.env.VITE_BASE || '/',
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  server: {
    port: 3004,
    host: '0.0.0.0',
    proxy: {
      '/api': {
        target: 'http://localhost:8004',
        changeOrigin: true,
      },
    },
  },
})
