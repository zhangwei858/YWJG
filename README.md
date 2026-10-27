<div align="center">
  <h1>
    <img src="https://api.qrserver.com/v1/create-qr-code/?size=50x50&data=https://hospital.medical-supervision.cn" width="40" height="40" alt="Logo">
    医院医务监管系统 (YWJG)
  </h1>

  [![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
  [![FastAPI](https://img.shields.io/badge/FastAPI-0.100+009579.svg)](https://fastapi.tiangolo.com)
  [![Vue.js](https://img.shields.io/badge/vue.js-3.x-4FC0D0.svg)](https://vuejs.org/)
  [![TypeScript](https://img.shields.io/badge/typescript-5.x-3178C6.svg)](https://www.typescriptlang.org/)
  [![MySQL](https://img.shields.io/badge/mysql-8.0-4479A1.svg)](https://dev.mysql.com/)
  [![Docker](https://img.shields.io/badge/docker-ready-2496ED.svg)](https://www.docker.com/)

  <p align="center">
    一套覆盖医疗质量管理、DRG/DIP 分组分析、医政管理与权限控制的微服务架构系统。
  </p>

  <p align="center">
    <a href="#快速开始">快速开始</a>
    ·
    <a href="#文档索引">文档索引</a>
    ·
    <a href="#项目结构">项目结构</a>
  </p>
</div>

---

## ✨ 核心特性

- **微服务架构**：前后端分离，后端按业务域拆分为 6 大核心服务（门户、医政、质控、DRG、用户中心、数据集成）。
- **单点登录 (SSO)**：基于 JWT 实现统一认证与跨服务跳转，支持 Refresh Token 自动续期（三层递进处理）。
- **全链路审计**：数据库触发器自动记录所有敏感操作日志，支持用户上下文追溯。
- **自研迁移体系**：自研 Migration Runner，支持数据库结构的版本化管理与自动同步。
- **代码变更强制治理**：集成 `CHANGELOG-AI.md` 机制，AI 协同开发的每一处改动都有迹可循。

---

## 📚 文档索引

为了方便您快速了解项目，请查看以下核心文档：

| 📄 文档名称 | 说明 | 链接 |
| :--- | :--- | :--- |
| **代码修改日志** | 记录 AI 协作开发的每次重要改动、修复与重构。 | [CHANGELOG-AI.md](./CHANGELOG-AI.md) |
| **服务架构全景图** | 系统架构图（6 服务）、数据流向、认证机制、技术约束说明（可视化版见 [HTML](./docs/服务架构全景图.html)）。 | [docs/服务架构全景图.md](./docs/服务架构全景图.md) |
| **数据库结构说明** | 核心表结构、视图、函数、触发器详细设计（含 t_drg_mr 拆分后结构）。 | [docs/数据库结构说明.md](./docs/数据库结构说明.md) |
| **数据集成设计方案** | data-front 统一接入、ods 落地、同步/消费双任务数据契约。 | [docs/dataResult数据对接设计方案.md](./docs/dataResult数据对接设计方案.md) |
| **data-front 服务设计** | 数据集成服务（第 6 服务）的详细设计方案。 | [docs/data-front服务设计方案.md](./docs/data-front服务设计方案.md) |
| **数据对接接口规范** | 提供给第三方（HIS 等）的视图与字段对接规范。 | [外部对接文档/YWJG数据对接接口规范.xlsx](./外部对接文档/YWJG数据对接接口规范.xlsx) |
| **Schema 所有权约定** | 各服务对数据库 Schema 的所有权边界与跨库访问契约。 | [docs/数据库Schema所有权与变更约定.md](./docs/数据库Schema所有权与变更约定.md) |
| **部署指南** | 开发环境与生产环境的一键部署说明。 | [部署规范/部署指南.md](./部署规范/部署指南.md) |

---

## 🚀 快速开始

本项目支持 Docker Compose 一键启动所有服务。

```bash
# 1. 克隆仓库
git clone https://github.com/zhangwei858/YWJG.git
cd YWJG

# 2. 创建容器网络并启动基础设施（MySQL 8.0 + Redis；Nginx 网关只在生产编排 start-prod.sh 中）
docker network create platform-net 2>/dev/null || true
cp env.conf.example env.conf          # 按提示填写口令；env.conf 不入库
docker compose -f docker-compose.infra.yml up -d

# 3. 准备 Python 虚拟环境（start-dev.sh 优先使用 services/.venv，缺失才回退仓库根 .venv）
python -m venv services/.venv
services/.venv/Scripts/pip install -e packages/shared-python   # Linux/macOS 用 services/.venv/bin/pip
for s in cooperation-main uaca-pre quota administration bern-drg data-front; do
  services/.venv/Scripts/pip install -r "services/$s/backend/requirements.txt"
done

# 4. 启动所有服务（各服务启动时自跑 migration，五个域库的表/视图/触发器会自动建齐）
./start-dev.sh
```

启动成功后，访问门户：`http://localhost:3001`

---

## 📁 项目结构

```plaintext
YWJG/
├── docs/                 # 核心文档 (架构图、DB 说明)
├── services/             # 后端与前端微服务
│   ├── cooperation-main/ # 门户层 (Vue3 + FastAPI)
│   ├── uaca-pre/         # 用户中心 (Auth, Sys User)
│   ├── administration/   # 医政管理 (医师、资质、排班)
│   ├── quota/            # 配额质控 (首页质控、DRG指标)
│   ├── bern-drg/         # DRG/DIP 分组分析
│   └── data-front/       # 数据集成 (HIS 接入、ods 落地、跑批调度)
├── packages/             # 共享包
│   ├── shared/           # 前端共享组件 (request, sso)
│   └── shared-python/    # 后端共享库 (security, database)
├── deploy/               # 部署脚本与配置
├── qa-tests/             # E2E 测试与 API 测试脚本
├── docker-compose.infra.yml
└── start-dev.sh
```

---

## 📝 License

本项目为商业/医疗用途设计，未经授权请勿随意复制或使用。
