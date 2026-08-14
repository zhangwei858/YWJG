# 项目指引

## 开发约束

1. **严禁使用 ORM**：数据访问层使用 asyncpg + 原生明文 SQL，SQL 集中在 `src/sql/*.py`
2. **Python 3.11+**：使用类型提示，遵循 PEP 8 + Black 风格（行宽 88）
3. **PostgreSQL 16**：业务主库，使用视图/函数/触发器封装复杂逻辑
4. **Vue 3 + TypeScript**：前后端分离，API 驱动
5. **敏感数据加密**：身份证号、手机号 AES-256-GCM 加密存储
6. **全链路审计**：所有写操作通过触发器自动记录到 audit_log

## 目录结构

```
medical-supervision/
├── sql/init/         # 数据库初始化脚本（按编号顺序执行）
├── services/
│   ├── backend/      # FastAPI 后端
│   │   └── src/
│   │       ├── api/v1/     # API 路由
│   │       ├── core/       # 安全、依赖、异常
│   │       ├── models/     # 数据模型
│   │       ├── schemas/    # Pydantic Schema
│   │       ├── sql/        # 原生 SQL（集中管理）
│   │       └── services/   # 业务服务层
│   └── frontend/     # Vue3 前端
└── scripts/          # 启动脚本
```

## 数据库连接

- 主机：localhost:5432
- 数据库：medical_supervision
- 用户：med_admin / MedAdmin@2026!
- 管理用户：postgres（本地 Homebrew 默认无密码）
