# 医院医务监管系统（本地 Demo 版）

> 第1轮交付：基础架构 + 医师档案管理

## 快速启动

```bash
# 1. 初始化数据库（首次执行）
bash scripts/init-db.sh

# 2. 一键启动前后端
bash scripts/start-demo.sh
```

## 访问地址

| 服务 | URL |
|------|-----|
| 前端页面 | http://localhost:5173 |
| 后端 API | http://localhost:8000 |
| Swagger 文档 | http://localhost:8000/docs |

## 默认账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| user_admin | Test@123 | 系统管理员 |
| user_med_admin | Test@123 | 医务科管理员 |
| user_phys_0001 | Test@123 | 普通医师 |

## 技术栈

- 后端：Python 3.11+ / FastAPI / asyncpg / 原生 SQL（无 ORM）
- 前端：Vue 3 + TypeScript + Element Plus + Vite
- 数据库：PostgreSQL 16
- 缓存：Redis（可选，Demo 阶段预留接口）

## 目录结构

详见 `CLAUDE.md`
