# Brooks-Lint Architecture Audit — YWJG

**Mode:** Architecture Audit
**Scope:** YWJG 全项目 —— 6 个后端服务 + 6 个前端 SPA + 2 个共享包 + 5 个 MySQL 域库；分支 `refactor/metrics-governance-2026-1104` @ `42547d5`
**Health Score:** 76/100

架构治理（SQL 归位、Schema 契约、迁移校验和）成熟，但"跨域依赖"的边界治理存在一个整域盲区：`datafront` 不在所有权门禁和约定文档中，而 3 个服务正在直写它的调度表；质量指标域同时被拆在 3 个服务里，没有单一 owner。

> 配置：未发现 `.brooks-lint.yaml`，使用默认配置（`balanced`，全风险开启，无忽略）。
> 与 2026-11-05 Health Dashboard 的 Architecture 93 分不可直接比较：健康看板是每维最多 3 条的轻量扫描，本次是完整架构审计（4 Warning + 4 Suggestion）。

---

## 一、审计范围与方法

| 步骤 | 手段 | 实际执行 |
|------|------|----------|
| 0 上下文采集 | 目录、清单、入口、导入关系 | 读取 `package.json` workspaces、六服务 `main.py`/`database.py`、`docs/服务架构全景图.md` |
| 1 依赖图 | 服务级依赖 + Mermaid | 见第二节 |
| 2 依赖失序扫描 | 环、反向依赖、fan-out、分层规则 | Python AST 相对导入解析、`schema_check.py` 阅读与实跑 |
| 3 领域模型失真 | 模块命名、边界跨越、ACL | 质量域三方拆分、data-front ODS 接入层 |
| 4 其余四风险 | 重复、偶然复杂度、变更传播、认知负荷 | md5 分组、跨服务逻辑比对、门户/菜单双份维护 |
| 5 可测性接缝 | 基础设施边界是否可替换 | `Database` 单例与 SQL 模块绑定方式 |
| 6 Conway 定律 | 架构与团队结构 | 团队结构未知 → 按技能规则记录为上下文缺失并跳过 |

**实测命令与结果**：

```bash
python qa-tests/schema_check.py
# ERROR=0  KNOWN-VIOLATION=2  S7-WHITELIST=0  WARN=0，退出码 0
```

---

## 二、Module Dependency Graph

```mermaid
graph TD
    subgraph FE["前端 SPA（6 个部署单元）"]
        FP["portal :3001"]
        FA["administration :3004"]
        FQ["quota :3003"]
        FD["bern-drg :3006"]
        FF["data-front :3007"]
        FU["uaca-pre :3002"]
        FSH["@ywjg/shared"]
    end

    subgraph BE["后端服务（6 个部署单元）"]
        CM["cooperation-main :8001<br/>fan-out: 16"]
        UC["uaca-pre :8002"]
        QT["quota :8003<br/>fan-out: 16"]
        AD["administration :8004<br/>fan-out: 1"]
        BD["bern-drg :8006<br/>fan-out: 7"]
        DF["data-front :8007"]
        SH["ywjg_common（shared-python）"]
    end

    subgraph DB["MySQL 8.0 五域库（136 表）"]
        PUB[("public")]
        ADM[("admin 43 表")]
        QUO[("quota 16 表")]
        DRG[("drg 26 表 + 2 视图")]
        DFD[("datafront 34 表")]
    end

    HIS["外部 HIS / 第三方源库"]

    FP --> CM
    FA --> AD
    FQ --> QT
    FD --> BD
    FF --> DF
    FU --> UC
    FP -.->|"launch URL"| FA
    FP -.->|"launch URL"| FQ
    FP -.->|"launch URL"| FD
    FP -.->|"launch URL"| FF
    FP -.->|"launch URL"| FU
    FA --> FSH
    FQ --> FSH
    FD --> FSH
    FF --> FSH
    FU --> FSH

    CM --> SH
    UC --> SH
    QT --> SH
    AD --> SH
    BD --> SH
    DF --> SH

    CM -->|"owns"| PUB
    CM -->|"read 8"| ADM
    CM -->|"read 5"| QUO
    UC -->|"owns sys_* / audit"| PUB
    UC -->|"read 1"| ADM
    AD -->|"owns"| ADM
    AD -->|"owns department"| PUB
    QT -->|"owns"| QUO
    QT -->|"read 15"| DRG
    QT -->|"read 1"| ADM
    BD -->|"owns"| DRG
    BD -->|"read 2 / write 1"| QUO
    BD -->|"read 5"| ADM
    DF -->|"owns"| DFD
    HIS -->|"ODS 同步"| DF
    DFD -.->|"ODS 读 + 调度表写"| AD
    DFD -.->|"ODS 读 + 调度表写"| QT
    DFD -.->|"ODS 读 + 调度表写"| BD

    classDef critical fill:#ff6b6b,stroke:#c92a2a,color:#fff
    classDef warning fill:#ffd43b,stroke:#e67700
    classDef clean fill:#51cf66,stroke:#2b8a3e,color:#fff

    class AD,QT,BD,DF,DFD warning
    class CM,UC,FP,FA,FQ,FD,FF,FU,FSH,SH,PUB,ADM,QUO,DRG,HIS clean
```

> 实线 = 代码/部署依赖；虚线 = 运行时链接或跨库读写。`CM` 与 `QT` 的 fan-out 超过 5，但二者分别是门户聚合层与分析服务，属于职责内扇出；`DFD` 的虚线是本审计新增的高风险边（见 W-1）。

---

## 三、Findings

### 🟡 Warning

#### [R5] Dependency Disorder — datafront 域不在所有权门禁内，3 个消费服务直写其调度表 (Warning)

- **Symptom**：`SCHEMA_OWNER` 只登记 `admin/drg/quota`（`qa-tests/schema_check.py:31`），《数据库Schema所有权与变更约定》2.1 也只列这 3 个域（`docs/数据库Schema所有权与变更约定.md:38-44`）。但 administration / bern-drg / quota 的 `sql/consume.py` 各自对 `datafront.df_consume_task`、`datafront.df_batch` 执行 INSERT/UPDATE，共 12 处写语句（admin `consume.py:33,59,70,82`；bern `consume.py:38,72,83,95`；quota `consume.py:33,60,71,83`），并读取 `datafront.ods_*`（admin 2 张、bern 3 张、quota 2 张）。门禁实测 `ERROR=0 / WARN=0`，因为 `owner_of("datafront", …)` 返回 `None`，整域被跳过。
- **Source**：Clean Architecture — Stable Dependencies Principle / Acyclic Dependencies；Software Engineering at Google — Dependency Management。
- **Consequence**：data-front 修改 `df_consume_task` / `df_batch` 的列或语义时，3 个服务的跑批调度会在运行时失败；门禁与约定文档都不会提示。调度表是数据接入链路的控制面，失效会导致病案/医嘱数据停止更新。
- **Remedy**：`SCHEMA_OWNER` 增加 `"datafront": "data-front"`，并把 12 处调度写登记进 `CONTRACT_WRITES` 与约定 3.2a——现有盲区会立即暴露并进入评审；长期把调度状态写入收口到 data-front API 或共享调度客户端。

#### [R6] Domain Model Distortion — 质量指标域被拆到 3 个服务，无单一 owner (Warning)

- **Symptom**：指标目录与数据在 quota（`t_quota_qc_ind` / `t_quota_qc_data`）；看板页面与 API 在 bern-drg，且录入直写 quota 表（`services/bern-drg/backend/src/sql/quality.py:132`）；业务源数据在 administration（7 项自动指标读 5 张 admin 表，`sql/quality.py:198`、`quality_service.py:26`）。新增一项自动指标要同时改 quota 目录、bern 的 SQL CASE 与 `AUTO_ADMIN_CODES`、admin 源表、前端页面。
- **Source**：Evans — Bounded Context；Martin — Single Responsibility Principle。
- **Consequence**：质量指标生命周期没有单一 owner；每次指标调整要跨 3 个服务协调，quota 的列/口径迁移会直接破坏 bern 的写入与汇总。本次批次5 的 7 项自动取数就是这种三方改动的实例。
- **Remedy**：明确 quota 为质量指标域 owner（目录 + 数据 + 看板 API），bern 只做展示或改为调用 quota API；若保留现状，把“指标生命周期”写成一份契约（目录字段、自动/手工边界、写入接口），并补跨服务集成测试。

#### [R5] Dependency Disorder — 数据库边界无注入点，126 个执行函数不可单测 (Warning)

- **Symptom**：各服务在模块导入时创建单例 `db = create_database("drg")`（`services/bern-drg/backend/src/database.py:9`），SQL 模块以 `from ..database import db as _db` 绑定（`sql/quality.py:12`）；六服务 SQL 层共 126 个 `async def` 执行函数、87 处 `db.fetch*` 直接调用。纯 builder 函数（189 个 `def`）可测，执行层不可替换。
- **Source**：Feathers — Working Effectively with Legacy Code, Ch. 4: Seam Model。
- **Consequence**：业务查询只能连真库验证；`qa-tests/unit` 对 5 个服务的业务层 0 引用。任何口径改动都要重建数据库环境，回归不可重复（本次分支三处口径改动均为人工真库重算）。
- **Remedy**：把执行层收窄为可注入的 `QueryExecutor` 协议，或让 SQL 模块只返回 `(sql, params)` 交由 service 层通过注入的 executor 执行；先在 bern/quota 两个分析服务试点。

#### [R3] Knowledge Duplication — 病案 TEXT 数值清洗规则三处独立实现 (Warning)

- **Symptom**：同一正则 `^[0-9]+(\.[0-9]+)?$` + “脏值置 NULL”规则分别位于 drg 物化视图（`services/bern-drg/backend/db/migration/V13__materialize_medical_record_fact.sql:26`）、quota `sql/medical_analytics.py:166`、bern-drg `sql/medical_analytics.py:26`；两处服务层均用于次均费用/住院日统计。
- **Source**：The Pragmatic Programmer — DRY；Ousterhout — Information Leakage。
- **Consequence**：同一批病案在两个报表里可能算出不同的次均费用——只要规则在一处调整而另一处未跟上。本次治理刚统一了低风险死亡率口径，同类漂移仍留在费用口径上。
- **Remedy**：收敛到唯一出口（drg 侧视图暴露已清洗列，或 `ywjg_common` 提供唯一 SQL 片段）；至少加一条跨服务对账测试，同一病案样本在两个查询中必须返回相同值。

### 🟢 Suggestion

#### [R5] Dependency Disorder — 未登记跨库读只告警，不阻断合并 (Suggestion)

- **Symptom**：`schema_check.py:286` 对未登记跨库读只追加 `[WARN]`；`main()` 仅在 `errors` 非空时返回 1（:332-336）。当前 39 条跨库读全部白名单化，门禁输出 `WARN=0`。
- **Source**：Clean Architecture — Stable Dependencies；Winters et al. — Dependency Management。
- **Consequence**：新增跨域依赖可以“告警着”合入，白名单会从门禁退化为文档；边界侵蚀只能靠评审发现。
- **Remedy**：新增未登记跨库读应 ERROR（保留显式 `--allow-warn` 或 PR label 作为评审逃生口），或从约定文档生成白名单并与代码 diff。

#### [R3] Knowledge Duplication — AppHeader 4 份字节相同，未进共享包 (Suggestion)

- **Symptom**：administration / bern-drg / data-front / quota 四个前端的 `components/Layout/AppHeader.vue` 逐字节相同（70 行，md5 `fbe426…`）；`@ywjg/shared` 已存在，但没有布局组件导出。uaca-pre 与 cooperation-main 的页头各自不同。
- **Source**：Fowler — Refactoring（Duplicate Code）；Hunt & Thomas — DRY。
- **Consequence**：改一次登出/改密交互要同步 4 个文件；漏改会造成四个子应用行为不一致。
- **Remedy**：把 AppHeader 提升到 `@ywjg/shared` 的布局组件（接收标题/用户信息 props），四个子应用改为引用。

#### [R2] Change Propagation — 门户服务目录与子服务菜单双份维护 (Suggestion)

- **Symptom**：`Portal.vue:270-276` 硬编码每个服务的功能标签（actions）；子服务各自维护侧边栏菜单与路由。本分支删除 MDT 时，必须同时改 Portal.vue、administration 路由/侧边栏与后端路由。
- **Source**：Hunt & Thomas — Orthogonality；Brooks — communication overhead。
- **Consequence**：加/删一个页面要改门户 + 子服务菜单 + 路由三处；门户可能宣传已下线的页面（MDT 下线前正是如此）。
- **Remedy**：每个服务产出一份菜单清单（构建期 JSON 或共享配置），门户与侧边栏共同消费；下线页面只改一处。

#### [R3] Knowledge Duplication — 架构总览文档与约定文档漂移 (Suggestion)

- **Symptom**：`docs/服务架构全景图.md:240-242` 仍写 cooperation-main 只读 admin 7 张、quota 只读 drg 6 张；`docs/数据库Schema所有权与变更约定.md:104-112` 已更新为 admin 8 张、drg 15 张。本分支同步了约定文档，未同步总览。
- **Source**：Evans — Ubiquitous Language；Hunt & Thomas — DRY（同一事实两处表达）。
- **Consequence**：按总览评估影响面的评审者会低估跨域耦合一倍以上；两份架构文档矛盾时读者无法判断哪份权威。
- **Remedy**：更新总览两行；长期从 `ALLOWED_CROSS_READS` 自动生成跨库依赖小节。

---

## 四、Testability Seam Assessment

| 边界 | 现状 | 可替换性 | 结论 |
|------|------|----------|------|
| 数据库 | 模块级 `db` 单例；SQL 模块导入时绑定 | 只能 monkeypatch 模块属性，无注入接口 | **无有效接缝**（W-3） |
| Redis | `redis_client` 单例（共享包） | 测试可替换为内存实现（已有 `RedisClient` 内存模式） | 有接缝 |
| 外部源库 | `engine/source_adapter.py` 适配器 + `AdapterError` | 可按 db_type 替换适配器；已有单测覆盖连接参数 | 有接缝 |
| 迁移 | `ywjg_common/migration.py` 可独立调用 | 已在 CI 基线中运行 | 有接缝 |
| 前端 API | `createRequest()` 工厂 + `@ywjg/shared` | 可注入 mock adapter；已有会话安全单测 | 有接缝 |

唯一缺失的是数据库边界；这也是五个服务业务层零单测的直接原因。

---

## 五、Conway's Law Check

仓库无团队/CODEOWNERS 信息，Git 历史为单一作者，无法判断服务划分是否镜像团队沟通结构。按技能规则：**上下文缺失，跳过该检查**，不计分。服务划分本身与业务域（医务管理 / 质控指标 / DRG / 数据接入 / 认证 / 门户）一致，未发现“一个团队的逻辑落在另一个团队模块里”的证据。

---

## 六、评分

| 严重度 | 数量 | 扣分 |
|--------|------|------|
| Critical | 0 | 0 |
| Warning | 4 | −20 |
| Suggestion | 4 | −4 |
| **Health Score** | | **76/100** |

无 Critical：未发现依赖环或领域层直接依赖基础设施的强制证据；上述问题均属于“有明确后果但未证明严重暴露”的结构性风险。

---

## 七、复现命令

```bash
# 依赖环/分层（相对导入解析）
python - <<'EOF'
import ast, pathlib, collections
for svc in ["administration","bern-drg","cooperation-main","data-front","quota","uaca-pre"]:
    base = pathlib.Path("services")/svc/"backend/src"
    graph = collections.defaultdict(set)
    for p in base.rglob("*.py"):
        if "__pycache__" in str(p): continue
        rel = p.relative_to(base); layer = rel.parts[0] if len(rel.parts)>1 else "root"
        try: tree = ast.parse(p.read_text(encoding="utf-8"))
        except Exception: continue
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.level>0:
                parts = list(rel.parts[:-1])
                for _ in range(n.level-1):
                    if parts: parts.pop()
                if n.module: parts += n.module.split(".")
                tgt = "/".join(parts)
                if tgt: graph[layer].add(tgt.split("/")[0])
    print(svc, {k: sorted(v) for k, v in graph.items() if v})
EOF

# 所有权门禁（实跑）
python qa-tests/schema_check.py

# datafront 写点（门禁盲区证据）
grep -rn "INSERT INTO datafront\|UPDATE datafront" services/*/backend/src/sql/consume.py

# 跨库读白名单计数
grep -c '"admin\.\|"quota\.\|"drg\.\|"public\.' qa-tests/schema_check.py

# 数据库接缝
grep -rn "db = create_database\|from ..database import db as _db" services/*/backend/src

# 重复文件
find services packages -type f \( -name "*.ts" -o -name "*.vue" \) -not -path "*node_modules*" -exec md5sum {} + | sort | awk '{h[$1]=h[$1]" "$2; c[$1]++} END{for(k in c) if(c[k]>1) print c[k], h[k]}'
```

---

## 八、局限

1. 依赖图按“可部署单元”粒度绘制；服务内部的分层（api → services → sql）另以 AST 检查，未展开到函数级。
2. 跨库依赖来自代码中的显式 `` `库`.`表` `` 引用与 `ALLOWED_CROSS_READS`；配置驱动、运行期拼接的表名（如 data-front 的视图映射）未计入。
3. 无生产事故、发布频率、团队结构数据，Conway 检查跳过，Critical 门槛未触发。
4. 本次未复跑 API/E2E；架构结论全部来自源码、文档与静态门禁。

---

## Summary

按影响排序：先补齐 `datafront` 的所有权与写契约（W-1，门禁盲区 + 3 个写入方），再给质量指标域定 owner（W-2，三方改动的根因），然后恢复数据库接缝（W-3，测试与回归的前提）。其余四条为收敛性改进，可与下一次冗余治理合并执行。整体架构方向正确、分层无环，主要风险集中在“共享数据库集成”的边界治理，而不是代码结构本身。
