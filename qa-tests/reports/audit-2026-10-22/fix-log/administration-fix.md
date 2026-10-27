# administration 修复记录（2026-10-22，B4 批）

执行者：修复子代理 · 范围：仅 `services/administration/**`（backend src + frontend src + 本服务 `db/migration` 新增 V4/V5）
验证基线：master @ 50eca8b · 8004 uvicorn reload · token user_admin · 迁移已由服务启动 runner 自动登记（schema_migrations_administration: 1,2,4,5）
测试数据：统一 `FIXADM-` 前缀，收尾已全部软删（明细见文末）

## 已修复（每条先 live 复核属实再修）

### ADMIN-001 【P0】MDT 审批状态死锁 ✅
- 文件：`backend/src/services/mdt_service.py`（approve_mdt）
- 复核属实：approve(true) 置 1（待审批），complete 要求 3，全模块无置 3 路径。
- 修复：通过审批置 **3（已确认）**、拒绝置 2；同时允许对 0/1 两种状态审批（"待审批"状态由此可达）。
- live：create → approve(true) → `status=3 已确认` → complete → `status=4 已完成`（修前 complete 422）。

### ADMIN-002 【P0】医师创建 org_id 写错位 ✅
- 文件：`backend/src/services/physician_service.py`（create_physician INSERT 第 19 参数）
- 复核属实：库中 id=94 org_id=9002（= user_admin 的 user_id）。
- 修复：INSERT 显式传 `org_id` 入参（API 层早已传 `user.org_id`）；存量坏行由 V4 迁移回填（匹配"org_id 不在 public.institution 中或==创建人 user_id"的坏行，按创建人 sys_user.org_id 回填；id=94 已修为 1）。
- live：创建 `FIXADM-PRAC-001` → 库中 `org_id=1`（非操作者 user_id）。

### ADMIN-003 【P0】医师导出跨机构越权 ✅
- 文件：`backend/src/api/v1/physicians.py`（export 漏传 org_id）
- 修复：`export_physicians(q, user.org_id)`；服务端过滤逻辑本已存在。
- live：修后 `GET /physicians` total=8 与 `GET /physicians/export` 8 行一致（修前 list 6 vs export 8）。

### ADMIN-004 【P0】投诉转办主表不更新 ✅
- 文件：`backend/src/services/complaint_service.py`（transfer_complaint）
- 修复：同事务 UPDATE 主表 `dept_id`/`handler_id`；待登记(0)且指定处理人 → 置"处理中(1)"并写 assigned_at（与 update_complaint 指派规则一致）。
- live：create(dept 901) → transfer(to 902/handler 9002) → 详情 `dept_id=902, handler_id=9002, status=1 处理中`（修前全不变）。

### ADMIN-005 【P0】调查问卷无发布入口 ✅
- 文件：`backend/src/services/survey_service.py`（新增 publish_survey：0→1，校验题目非空/完整性/起止日期）；`backend/src/api/v1/surveys.py`（新增 `POST /surveys/{id}/publish`，权限 `survey:create`）；前端 `src/api/survey.ts`（publishSurvey）+ `src/views/SatisfactionSurvey.vue`（草稿行"发布"按钮）。
- live：submit（草稿）422 → publish 200 → 重复 publish 422 → submit 200。修前 publish 路由不存在（404）、提交永远 422。
- 契约核对：前端原先无任何发布入口（api/view 均无 status 写路径），本修复为新增能力，未破坏既有调用。

### ADMIN-006 【P0】前后端权限码表不一致 ✅（前端对齐部分）
- 说明：sys_permission 播种归 uaca 批（B3，平台级）；本批只做**码表统一**。
- 决策：以后端实际强制码为唯一口径（前端守卫/菜单全部换成后端码）。
- 改动文件：`frontend/src/router/index.ts`、`views/PhysicianList.vue` + 3 个 Sidebar。映射：`physician:*→t_admin_physician:*`（read/create/import/export/status:change）、`complaint:read→t_admin_complaint:read`、`committee:read→t_admin_committee:read`、`schedule:read→t_admin_schedule:read`、`notice:read→t_admin_notice:read`、`consultation:read|apply→t_admin_consult:read|apply`。
- **请 B3 批播种以下全量码**（后端 require_permission 实际引用，grep -u 全集）：
  assessment:read/write, core_system:read/write, credential:apply/approve/config/read/revoke, department:create/delete/read/update, drug_usage:read, incident:investigate/read/rectify/report, mdt:approve/complete/create/member/read, med_admin:read, new_tech:approve/create/read, policy:read/write, qc_alert:read/write, residency:apply/approve/read, risk:read/write, supervision:execute/plan:create/read/rectify/verify, surgery:apply/approve/read, survey:create/delete/read/submit, system_users, t_admin_committee:create/read, t_admin_complaint:create/read/transfer/update, t_admin_consult:apply/approve/complete/read, t_admin_notice:read/write, t_admin_physician:create/delete/export/import/read/status:change/title:change/update, t_admin_schedule:read/write, training:create/delete/enroll/read/start/submit/update, virtue:read/write, ward_round:read；**另含本批新增 `training:question:manage`**（ADMIN-008 题库答案可见权，见下）。
- live 佐证：播种前仅 admin 旁路可通，与审计结论一致；码表统一为播种后细粒度授权可用打好基础。

### ADMIN-007 【P1】新技术模块引用不存在列 ✅
- 文件：`backend/src/services/new_tech_service.py`（_format）；`api/v1/new_tech.py`（list/create 传 org_id）；迁移 V4（`t_admin_new_tech` 补 `org_id` 列+索引并回填）
- 复核属实：`approval_remark` 列不存在 → 详情必 500；`t.org_id` 过滤设计上必 500（API 实际末传，为死代码）。
- 修复：detail 的 `approval_remark` 改读 `committee_opinion`（库层无独立列，写入侧本就落该列；返回键名不变保前端契约）；org 过滤落地为真实列 + list/create 接 `user.org_id`（同 credential isolation 口径 `(org_id=$ OR org_id IS NULL)`）。
- live：`GET /new-tech/2` 500→200（approval_remark=''); 新建申请 rows org_id=1。

### ADMIN-008 【P1】题库接口明文泄露答案 ✅
- 文件：`backend/src/services/training_service.py`（_format_question/list_questions/get_question 增加 include_answer 开关）；`backend/src/api/v1/training.py`
- 修复：非题库管理者（权限码 `training:question:manage`，admin 旁路保留）调用题库 list/get 一律剥离 `correct_answer`/`explanation`；create/update 响应保留（属管理写路径时效回显）；考生侧 start_exam 本就剥离，未动。
- 前端契约核对：TrainingCourses.vue 的题目编辑依赖列表回显 correct_answer —— 管理者（admin 及持 manage 码者）仍可见，非管理者不可见（其也无 edit 信源）。**B3 需播种 `training:question:manage`**。
- live：start_exam 题目 `correct_answer` 字段不存在（断言 clean）。

### ADMIN-009 【P1】报名/考试 physician_id 错位 ✅
- 文件：`backend/src/services/training_service.py`（新增 get_user_physician + _resolve_physician_id）；`backend/src/api/v1/training.py`（start/submit 改走 sys_user.physician_id）
- 复核属实：enroll 用 `t_admin_physician.id`，start/submit 误用 `sys_user.id` 两主键空间，报名后考试必 404。
- 修复：start/submit 先经 `sys_user.physician_id` 反查医师档案；未关联账号 → 422 明确文案（修前 404 "报名记录不存在"）；enroll 顺带补医师存在性校验（吞错报名会让 start/submit 永远 404）。
- live：全程链路创建课程+题目+报名 → start 200 返回题目 → submit 判分成功（借用 user_admin.physician_id=96 临时关联完成验证后已复位 NULL）。

### ADMIN-010 【P1】同一报名无限重考刷分 ✅
- 文件：`backend/src/services/training_service.py`（submit_exam 前置检查）
- 修复：该报名存在 `passed=1` 记录即 422 拒绝交卷（及格即锁定）；未及格可重考。未引入次数上限（避免单方面定业务口径）。
- live：提交通过 → 二次提交 422 "该课程考试已通过，不能重复交卷"；另一未及格报名重考通过且未受阻。

### ADMIN-011 【P1】排班重复创建裸 500 ✅
- 文件：`backend/src/services/schedule_service.py`（create/update 冲突检测）
- 修复：事务内查（physician,date,shift）冲突：活跃行 → `ConflictError` 409；软删行占用唯一键 → create 复活该行覆写内容 / update 先清理挡路软删行再更新。
- live：重复创建 500（MySQL 1062 原文）→ **409 "该医师当日此班次已有排班记录"**。

### ADMIN-012 【P1】状态切换裸 SIGNAL + 离职资质不吊销 ✅
- 文件：`backend/src/services/physician_service.py`（change_physician_status）
- 修复：服务层预校验 2→1 非法流转（422 业条文案，不再让 DB 函数 SIGNAL 穿透成 500）；置为离职(2) 后同流程调用 `credential_service.batch_revoke_by_physician`（status 1→3，与手动吊销同口径）。注：库中无在职医师有效资质数据，联动分支 live 未触发，逻辑对照 revoke_credential 口径编写。
- live：2→1 → **422 "离职医师不可直接变更为在职，请先通过复职流程办理"**（修前 500 原始函数报错）；2→3→1 合法流转 200。

### ADMIN-014 【P1】整改状态机 1 直达 3、状态 2 永不可达 ✅
- 文件：`backend/src/services/incident_service.py`（新增 dispatch）、`backend/src/api/v1/incidents.py`（`POST /incidents/{id}/dispatch`，权限 `incident:investigate`）、`backend/src/schemas/quality.py`（IncidentDispatch）；前端 `src/api/quality.ts`（dispatchIncident）、`views/IncidentList.vue`（status==1 显示"派发整改"、status==2 才显示"提交整改"）。
- 修复：明确状态机 上报(0)→调查(1)→**派发整改(2)**→已整改(3)；rectify 仅允许 status=2 与派发齐布。
- live：0 状态 rectify 422；investigate → 1；rectify@1 422；dispatch → 2；rectify@2 → 3 全链通过。

### ADMIN-015 【P1】申请单号/会议号 COUNT 撞号 ✅
- 文件：`backend/src/services/new_tech_service.py`（apply_no 改 `fn_nextval('admin.seq_new_tech_no')`）；`backend/src/services/committee_service.py`（meeting_no 改 `fn_nextval('admin.cm_meet_{committee_id}')` 原子递增）；V4 序列种子 + **V5**（存量 apply_no 最大流水回灌序列，避免新旧方案撞号）。
- live：4 个并发创建 POST 全绿（编号 0002~0007 无重复无 500）；委员会会议连续 3 次创建编号 CM-0001-001/002/003。注：`fn_nextval` 因领取即占位（领取后请求失败不回收），允许放大号但绝不重号。

### ADMIN-017 【P1】排班机构隔离失效 ✅
- 文件：`backend/src/services/schedule_service.py`（create/update 传 org_id，update 用 COALESCE 补缺口行）；`backend/src/api/v1/schedules.py`；V4 存量 org_id IS NULL 行按创建人机构回填（库中 2 行已回填 1）。
- live：新建排班 `t_admin_schedule.org_id=1`（修前线全部 NULL → 对一切机构可见）。

### ADMIN-019 【P2】资质统计无机构过滤 ✅
- 文件：`backend/src/services/credential_service.py`（get_statistics 加 org 参数，状态分布/类型分布/到期预警三查询同口径 `(c.org_id=$1 OR c.org_id IS NULL)`）；`backend/src/api/v1/credentials.py` 传 user.org_id。
- live：`/credentials/statistics` 200（表空全 0）；SQL 含 org 子句执行无 500。

### ADMIN-020 【P2】培训模块事务缺 set_user_context，审计无操作人 ✅（B9 补登）
- 文件：`backend/src/services/training_service.py`
- 修复：现有 8 处 `set_user_context`（:33,81,118,135,178,205,244,349），覆盖课程增删改、题目增删改、报名、成绩插入；成绩 INSERT 同时改入事务，保证审计会话变量与业务写同连接。
- 说明：本项在 B4 已实际修复但 fix-log 两段均漏登（复核阶段按台账缺记挂 T-7），B9 收尾补记于此，代码未再改动。

### ADMIN-021 【P2】科室更新不防环 ✅
- 文件：`backend/src/services/department_service.py`（update 沿新 parent 链上溯，若回到自身 → 422）
- live：A(parent 901)→B(parent A) 后尝试 A.parent=B → **422 "不能将科室移动到其子科室之下…"**，树接口中 A/B 均正常在树（修前会双消失）。

### ADMIN-022 【P2】医师详情 title_change_count_this_year 硬编码 0 ✅
- 文件：`backend/src/services/physician_service.py`（按 `t_admin_phys_title_log` 当年 COUNT 实现，口径与列表 SQL 一致）
- live：详情返回真实计数值（验证行无职称记录 → 0，与列表口径一致，无语法/取参错误）。

## 未修复项与原因
- ~~**ADMIN-006（播种部分）**：sys_permission 播种归 B3（uaca 迁移，平台级）~~ → **已闭（B9）**：uaca-pre `V6__seed_training_question_manage_perm.sql` 补种 `training:question:manage` 并绑 admin，live `sys_permission`=112、迁移历史 1~6。
- **ADMIN-013【P1】职称变更无列表/审核**：属新功能（列表+审批接口+前端审批页），非既有缺陷的最小修复；本批工时未覆盖，留待产品/后续批次补齐闭环。未改动。
- **ADMIN-016【P1】合理用药 INNER JOIN 丢行**：复核代码属实（count 无 JOIN、明细 INNER JOIN），但"department_id=0 全院哨兵在前端筛选语义"需产品口径确认（列表如补 LEFT JOIN + '全院' 占位会改变前端列显示契约）；未单方面改统计口径。
- **ADMIN-018【P1】核心制度 TOCTOU 重复**：涉及 V 迁移加唯一键（存量同日同科重复行会先撞 DDL），需先产品确认存量清洗规则；未动。
- ~~**ADMIN-023【P3】通知已阅软删态不可恢复**：P3、触发面为运维/未来撤回功能，且改动触碰已验证的幂等计数逻辑，B4 未动~~ → **已修（B9）**：`notice_service.mark_read` 改为"复活软删行 → 兜底 INSERT IGNORE → 命中才 +1"，live 幂等/复活/计数三项已验（见 `fix-log/b9-fix.md`）。

## 验证结果汇总
- `services/.venv/bin/python -m pytest qa-tests/api qa-tests/backend -q`：**44 passed / 1 failed**（修前基线相同；failed 为 test_dimensions 用 root 无密码连库的测试自身 bug，非本批引入）。
- curl 前后对比：500→200/409/422、404(需发布接口)→新 200、列表/导出 6/8→8/8 等，见各条 live 记录。
- 迁移：V4（org_id 补列/回填/序列种子）、V5（序列回灌）均由 reload 启动时 runner 自动应用并登记（版本 1,2,4,5）。
- `.logs/dev/administration-backend.log`：最后一次 startup complete 后 **无 Traceback**（此前 2 处：1 处 reload 重启噪音、1 处为 ADMIN-015 修前撞号现场，均已在修复后消失）。
- 前端：`npm run build:local --workspace services/administration/frontend` ✓（vite build 成功，chunk 体积 warning 为既有基线现象）。
- 全量 GET 冒烟（qa-tests get-endpoint 扫描含 administration 全部读端点）200 正常。

## 测试数据清理（FIXADM- 前缀，全部软删）
- 医师 96/97（FIXADM-PRAC-001/002，含验证期状态流转）API 软删；`sys_user.physician_id`（user_admin 验证期临时 SET）已复位 NULL。
- 科室 906/907（FIXADM_科室A/B，环验证）API 软删。
- MDT 6 / 投诉 7+xfer 2 / 问卷 3+resp 1 / 不良事件 3+inv / 新技术申请 6-11 / 排班 6 / 课程 3+题 1+报名 5-8+成绩 5-7 / 委员会议 1-3：DB 软删（各模块无删除接口或状态不允许 API 删除）。
- 遗留现场（更早 QA 会话产生，未触碰）：`t_admin_mdt id=4(status=1)`、`t_admin_new_tech id=2,3,4`、application id=4 原编号 NT202610220001（V5 已把序列推进越过）；`fn_nextval` 号段推进为不可回退永久副作用（本批累计 <10 个号）。
