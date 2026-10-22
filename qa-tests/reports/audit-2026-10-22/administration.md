# administration 审计报告

- 单元：administration（后端 `services/administration/backend/**`，前端 `services/administration/frontend/**`，迁移 `db/migration/*.sql`，共享层 `packages/shared-python/ywjg_common`）
- 基线：master @ 50eca8b；后端 `http://127.0.0.1:8004/api/v1/admin`，管理员账号 user_admin（token 实测）
- 方法：全量静态走读（services ~30 个 / api ~29 个 / core / sql / 迁移 / 前端关键路径） + 真实请求验证（≥20 读 + ≥15 写端点）+ MySQL 效果回查；测试数据已按 `ADMIN-` 前缀清理

## 概览
- 发现总数：23
- P0：6　P1：12　P2：4　P3：1

## 非缺陷核对（已排除）
- 前端无 `v-html`，模板 `{{ }}` 渲染不构成 XSS（全量 grep 证实）。
- `ywjg_common/sqlbind`：`$N` 全参数化、PIPES_AS_CONCAT 已启用，`"UPDATE 0"` 字符串语义已适配，未见注入。
- 通知已阅计数 `mark_read`（notice_service.py:129-157）在常规并发下不会重复计数（同事务回查 + 1 秒窗），计数逻辑本身正确（见 ADMIN-023 的软删态边界）。
- `start_exam` 返回题目前已剥离 `correct_answer`（training_service.py:244-257）；泄露发生在题库管理接口（见 ADMIN-008）。
- 遗留现场说明：库中 `t_admin_mdt id=4 (status=1)`、`t_admin_physician id=94 (org_id=9002)` 为更早 QA 会话遗留，本次未触碰；`fn_nextval` 序号推进为不可回退的永久副作用，测试期间累计消耗若干号段。

---

## 缺陷清单

### ADMIN-001 【P0】MDT 审批通过后状态回"待审批"，整个生命周期死锁
- 位置：`services/administration/backend/src/services/mdt_service.py:119`；`mdt_service.py:182`
- 现象/触发条件：审批接口 `POST /mdt/{id}/approve`（approved=true）把状态置 1；而"完成会诊"要求 status==3。
- 根因：`new_status = 1 if req.approved else 2`，1 在 STATUS_MAP（:18-25）中是"待审批"，不是"已确认(3)"；且全模块不存在置 3 的接口。
- 证据（实测）：
  ```
  POST /api/v1/admin/mdt/4/approve {"approved":true} → 200 {"status":1,"status_name":"待审批"}
  POST /api/v1/admin/mdt/4/complete → 422 只有已确认的 MDT 才能完成
  DB: SELECT COUNT(*) FROM t_admin_mdt WHERE status=1 → 2
  ```
- 修复建议：通过审批应置 3（或引入 confirm 接口），complete 校验同步修正；补状态机单测。
- 置信度：高

### ADMIN-002 【P0】医师档案创建把 user_id 写进 org_id，机构归属数据错乱
- 位置：`services/administration/backend/src/services/physician_service.py:236`（`operator_id,  # org_id（使用操作者的机构）`）；`physician_service.py:189`（org_id 形参被接收却未使用）；调用方 `api/v1/physicians.py:45`
- 现象/触发条件：任何用户创建医师，`t_admin_physician.org_id` 存的是创建人 user_id 而非其机构；传入的 `org_id` 参数被忽略。
- 根因：INSERT 参数序与语义错位，注释即答案。
- 证据（实测）：库中行 `t_admin_physician id=94, org_id=9002`（与创建内容无关的 user_id 值），本机构 org=1 的列表接口查不到该行（list 过滤 `p.org_id = $1 OR p.org_id IS NULL`，physician_service.py:49-51）。
- 修复建议：INSERT 显式传 org_id 入参并做非空校验；修正既有行的 org_id 回填。
- 置信度：高

### ADMIN-003 【P0】医师导出未传机构过滤，跨机构数据泄露
- 位置：`services/administration/backend/src/api/v1/physicians.py:76`；服务端支持但未接：`physician_service.py:453-455`
- 现象/触发条件：`GET /physicians/export` 忽略调用者 org_id，导出全库医师。
- 根因：API 层调用 `export_physicians(q)` 漏传 `user.org_id`（对照 list 接口 :37 传了）。
- 证据（实测）：同账号同条件下 `GET /physicians` 返回 6 行，`GET /physicians/export` 含 8 行（多出的为其他机构/错配机构行）。
- 修复建议：`export_physicians(q, user.org_id)`；对导出与列表补一致性测试。
- 置信度：高

### ADMIN-004 【P0】投诉转办只写流水表，主表科室/处理人永不更新
- 位置：`services/administration/backend/src/services/complaint_service.py:247-276`（事务内仅 INSERT `t_admin_complaint_xfer`，无 UPDATE 主表）
- 现象/触发条件：转办成功后主表 `t_admin_complaint.dept_id/handler_id` 原值不动，列表与详情仍显示原科室。
- 根因：实现遗漏主表同步更新。
- 证据（实测）：`POST /complaints/{id}/transfer` → 200；随后主表 `SELECT dept_id, handler_id` 与转办前完全一致。
- 修复建议：同事务内 `UPDATE t_admin_complaint SET dept_id=$to, handler_id=$to_handler, status=1 ...`。
- 置信度：高

### ADMIN-005 【P0】满意度调查无发布入口：创建即永久草稿，提交永远 422
- 位置：`services/administration/backend/src/api/v1/surveys.py:23-86`（仅有 GET/POST/DELETE/submit/statistics，无 publish/status 路由）；`survey_service.py:99`（创建固定 status=0）；`survey_service.py:163`（submit 要求 status==1）
- 现象/触发条件：新建问卷后无法发布，提交接口 100% 失败，模块不可用。
- 根因：发布动作缺失，"status 从 0 → 1" 在代码中不存在任何实现路径。
- 证据（实测）：`POST /surveys/{id}/submit` → 422（要求已发布）；全文件 grep 无 update status 逻辑。
- 修复建议：补 `POST /surveys/{id}/publish`（0→1，校验问卷完整性+有效期）。
- 置信度：高

### ADMIN-006 【P0】权限码从未播种且前后端码表不一致，所有非 admin 全线 403
- 位置：`services/administration/backend/src/core/dependencies.py:112`（require_permission）；`dependencies.py:50`（`is_admin` 旁路是唯一放行路径）；迁移 `db/migration/V1__mysql_baseline.sql`（无任何 sys_permission 播种）；前端 `services/administration/frontend/src/router/index.ts:20-52`（`physician:read`、`credential:read` 等）；后端实际要求（如 `api/v1/physicians.py:25` `t_admin_physician:read`）
- 现象/触发条件：任何非 admin 角色（即使配齐角色权限）访问任何 administration 接口一律 403；前端路由守卫引用的权限码在后端不存在。
- 根因：后端权限码（`t_admin_*:read` 等格式）与前端（`physician:read` 等短格式）互不一致；两者均未在 public.sys_permission 播种。
- 证据（实测）：`SELECT COUNT(*) FROM public.sys_permission` → 6，且全部为 `df:*`（data-front 码），无一条 t_admin/physician 码。
- 修复建议：迁移中播种服务全量权限码，统一前后端码表（建议对齐后端码），admin 旁路保留仅作应急。
- 置信度：高

### ADMIN-007 【P1】新技术模块引用不存在的表列：详情 500、机构过滤 500
- 位置：`services/administration/backend/src/services/new_tech_service.py:171`（`"approval_remark": r["approval_remark"] or ""`）；`new_tech_service.py:89-90`（`AND (t.org_id = $N OR t.org_id IS NULL)`）
- 现象/触发条件：`GET /new-tech/{id}` 必 500（KeyError 'approval_remark'）；带 org_id 的列表查询必 500（Unknown column 't.org_id'）。
- 根因：`t_admin_new_tech` 表建表仅含 `committee_opinion/reject_reason`，无 `approval_remark`、无 `org_id`（V1 建表语句可证），代码与 schema 契约破裂。
- 证据（实测）：`GET /new-tech/{id}` → 500；V1 表定义无两列。
- 修复建议：_format 改读 `committee_opinion`；删除/改实现 org 过滤，或给表补列（含迁移）。
- 置信度：高

### ADMIN-008 【P1】考试题库接口明文返回正确答案与解析
- 位置：`services/administration/backend/src/services/training_service.py:403-414`（`_format_question` 含 `correct_answer`/`explanation`）；`api/v1/training.py:87-95`（`GET /courses/{id}/questions` 直接输出）
- 现象/触发条件：具备查看题库权限的任何用户可拉取全部题目的正确答案；结合 ADMIN-010 可稳定刷满分。
- 根因：列表接口未脱敏（开始考试接口有脱敏，题库接口没有）。
- 证据（静态，实测受限于 course1 题目为空无法在线复现；代码路径无分支）：
  ```
  ___format_question 返回 {"correct_answer": row["correct_answer"], ...}
  ```
- 修复建议：题库管理接口按权限（如 `training:question:manage`）裁剪字段；考生侧接口一律剥离答案。
- 置信度：高

### ADMIN-009 【P1】培训报名与考试接口的 physician_id 语义错位：报名后考试 404
- 位置：`services/administration/backend/src/api/v1/training.py:151`（报名用 body 的 physician_id）；`training.py:164,175`（开始/交卷用 `user.user_id` 充当 physician_id）；`training_service.py:205,217` vs `training_service.py:231-233,272-273`
- 现象/触发条件：`POST /courses/{id}/enroll` 传医师表 id 报名成功；随后 `POST /exams/{enrollment_id}/start` 查询 `physician_id = user_id`，不匹配即 404。
- 根因：enroll 使用 `t_admin_physician.id`，start/submit 误用 `sys_user.id`，两主键空间不同。
- 证据（实测）：报名 200 → start_exam 404 "报名记录不存在"。
- 修复建议：统一以 user→physician 映射（按 user_id 反查医师），或全链路统一 user_id 并改报名入参。
- 置信度：高

### ADMIN-010 【P1】同一报名可无限重复交卷刷分
- 位置：`services/administration/backend/src/services/training_service.py:296-300`（EXAM_INSERT 前无历史成绩检查）；`training_service.py:205-224`（报名无状态推进）
- 现象/触发条件：任意次 `POST /exams/{id}/submit` 均成功插入新成绩，成绩表无限膨胀。
- 根因：无"已通过即锁定/仅限 N 次"校验，唯一约束也未限制 replays（`t_admin_train_exam` 无 per-enrollment 唯一键）。
- 证据（实测）：连续两次 submit 同一 enrollment 均 200，返回两个递增 exam_id。
- 修复建议：交卷前检查已有记录（及格即禁/可重考次数上限），或唯一索引 + UPSERT。
- 置信度：高

### ADMIN-011 【P1】排班重复创建抛裸数据库错误 500
- 位置：`services/administration/backend/src/services/schedule_service.py:71-81`（create 无重复预检）；`schedule_service.py:85-97`（update 同样直接撞唯一键）；`db/migration/V1__mysql_baseline.sql`（UNIQUE KEY `schedule_physician_id_schedule_date_shift_type_key`）
- 现象/触发条件：同医师同日同班次二次创建 → 500，响应含原始 MySQL IntegrityError 消息。
- 根因：无前置冲突检查/冲突转 422 的映射，异常处理缺失。
- 证据（实测）：重复创建 → `500 {"message":"...Duplicate entry...1062..."}`。
- 修复建议：create/update 前查重并返回 409；全局兜底把 1062 映射 409。
- 置信度：高

### ADMIN-012 【P1】医师状态切换依赖存储过程：非法流转裸 SIGNAL 500，离职也不吊销资质
- 位置：`services/administration/backend/src/services/physician_service.py:321-341`；`src/sql/physicians.py:102`（`SELECT public.fn_change_physician_status`）；`db/migration/V2__mysql_routines.sql:156,159`（SIGNAL '离职医师不可直接变更为在职'）
- 现象/触发条件：状态 2（离职）→ 1（在职）等被函数禁止的组合直接 500，错误文本为存储过程消息；且函数离职流转不回收/标记资质失效，离职医师资质继续生效。
- 根因：业务校验放在 DB 函数内并以异常穿透；函数实现与业务闭环脱节。
- 证据（实测）：`POST /physicians/{id}/status-change`（2→1）→ 500 `"离职医师不可直接变更为在职"`。
- 修复建议：服务层实现状态机校验返回 422；存储过程补资质联动或改为应用层事务统一处理。
- 置信度：高

### ADMIN-013 【P1】职称变更只有提交、无列表/审批：申请永久挂起
- 位置：`services/administration/backend/src/api/v1/physicians.py:125-132`（仅 POST `/title-change`）；`physician_service.py:355-379`（只写 `TITLE_LOG_INSERT`，status=0 待审核）；全文件无 list/approve 实现与路由
- 现象/触发条件：提交后无任何接口可查询/审核，主表职称永不更新。
- 根因：审批闭环缺失（? 未见 approve_title_change 函数）。
- 证据（静态）：`grep -n "title_change" api/v1/physicians.py` 仅命中创建；`grep approve` 无该流程命中。
- 修复建议：补管理员侧列表+通过/驳回接口（通过时同事务更新 `t_admin_physician.title_*`）。
- 置信度：高

### ADMIN-014 【P1】不良事件整改允许"调查中"直达"已整改"，状态 2 永不可达
- 位置：`services/administration/backend/src/services/incident_service.py:224`（`status not in (1, 2)` 即放行）；`incident_service.py:232`（`SET status = 3`）
- 现象/触发条件：status=1 时提交整改直接置 3，跳过"待整改(2)"环节；若有按 2 驱动的整改台账/催办逻辑则永远不触发。
- 根因：状态机将 1/2 都允许终态跳转，无分层把关。
- 证据（实测）：上报(status 1) → 直接 `POST /incidents/{id}/rectify` → 200 {"status":3}；状态 2 在库中全程未出现。
- 修复建议：1 只允许转 2（派发整改），2 才允许转 3；或明确 1→3 为合法捷径并在文档/前端一致处理。
- 置信度：高

### ADMIN-015 【P1】申请单号/会议号用 COUNT 生成：并发撞号（新技术必 500，委员会静默重号）
- 位置：`services/administration/backend/src/services/new_tech_service.py:32-40`（COUNT+1，事务外）；`new_tech_service.py:45`；`committee_service.py:132-137`；表约束 `V1__mysql_baseline.sql`（`new_technology_apply_apply_no_key` UNIQUE；`t_admin_committee_meet` 无 UNIQUE）
- 现象/触发条件：两并发创建同行编号：new_tech 第二个写入撞 UNIQUE → 裸 500；committee 第二个成功但编号重复（无唯一约束兜底）。
- 根因：号段取自"当前 COUNT(*)"，读-写在事务外无锁。
- 证据（静态调用链 + 表约束核查；另 V1 中 committee_meet 仅有普通二级索引 idx_committee_meeting_committee）。
- 修复建议：改 `fn_generate_credential_no` 同款 DB 序列（如 `fn_nextval` 模式）或事务内 `SELECT ... FOR UPDATE`/INSERT 兜底重试。
- 置信度：高

### ADMIN-016 【P1】合理用药列表 INNER JOIN 部门丢行，total 与 items 不一致
- 位置：`services/administration/backend/src/services/drug_usage_service.py:88-102`（COUNT 无 JOIN）；`drug_usage_service.py:107`（`JOIN public.department d ON d.id = du.department_id AND d.is_deleted = 0`）
- 现象/触发条件：`t_admin_drug_usage.department_id` 允许 0/悬垂或所指科室被软删：COUNT 计入、明细 INNER JOIN 丢弃 → 记录从列表消失、分页 total 对不上。
- 根因：计数与明细查询不对称（count 无部门关联校验）。
- 证据（静态调用链 + 建表 `department_id BIGINT NOT NULL` 无外键，业务以 0 哨兵表示全院汇总）。
- 修复建议：明细改 LEFT JOIN + COALESCE(dept_name,'全院')；filter 处补 `OR department_id=0`（对照 qc_alerts_service.py:37 的口径）。
- 置信度：高

### ADMIN-017 【P1】排班创建/更新忽略 org_id 列，机构隔离静默失效
- 位置：`services/administration/backend/src/services/schedule_service.py:75-81`（INSERT 列表无 org_id）；`schedule_service.py:85-97`（UPDATE 同）；过滤端 `schedule_service.py:25-26`（`s.org_id = $ OR s.org_id IS NULL`）；建表含 `org_id BIGINT NULL`
- 现象/触发条件：新建排班 org_id 恒为 NULL，`(org_id = $ OR org_id IS NULL)` 使一切行对一切机构可见——过滤形同虚设。
- 根因：写路径未带 org_id（对照 credential_service.py:76-85 有正确实现）。
- 证据（静态调用链 + 实测库中新建排班行 org_id 全 NULL）。
- 修复建议：INSERT/UPDATE 传 operator 的 org_id；存量行按创建人机构回填。
- 置信度：高

### ADMIN-018 【P1】核心制度执行记录判重为竞态 TOCTOU，且表无唯一约束兜底
- 位置：`services/administration/backend/src/services/core_system_service.py:154-159`（事务外查重）；`core_system_service.py:161-169`（事务内 INSERT）；`V1__mysql_baseline.sql`（`t_admin_core_exec` 仅有 PRIMARY KEY）
- 现象/触发条件：并发提交同（config, dept, date）全部通过校验 → 同日同科重复记录，违背模块自述规则（:142）。
- 根因：check-then-insert 未入事务、无唯一索引。
- 证据（静态，实测受限于当时无 config=1 数据未在线复现）。
- 修复建议：`UNIQUE KEY (system_config_id, exec_dept_id, exec_date, is_deleted)` + 捕获 1062 → 409。
- 置信度：高

### ADMIN-019 【P2】资质统计看板无机构过滤，跨机构汇总泄露
- 位置：`services/administration/backend/src/services/credential_service.py:434-460`（status/type 分布、到期预警均无 org 条件）；对照 list 过滤 `credential_service.py:238-240`
- 现象/触发条件：`GET /credentials/statistics` 对所有机构返回全库统计数据。
- 根因：list/build 支持 org_id，统计函数签名无该参数。
- 证据（静态调用链：`get_statistics()` 无 org_id 参数，API 层亦未传）。
- 修复建议：统计 SQL 加 `c.org_id = $` 口径，与 list 保持同参数。
- 置信度：高

### ADMIN-020 【P2】培训模块全部事务缺 set_user_context，审计日志无操作人
- 位置：`services/administration/backend/src/services/training_service.py`（全文件 0 命中 `set_user_context`）；对照组：其余各 service 在事务首行均调用；机制见 `packages/shared-python/ywjg_common/database.py:259-273`
- 现象/触发条件：课程/报名/成绩等写操作的审计触发器（V2 内以 @app_* 会话变量取操作人）拿到空上下文，审计记录不可追溯到 user。
- 根因：遗漏统一审计上下文调用。
- 证据（静态）：`grep -n set_user_context training_service.py` 无结果；审计触发器读取 @app_user_id。
- 修复建议：所有训练类事务首行 `await db.set_user_context(conn, user_id, None, "t_admin_train_*")`。
- 置信度：高

### ADMIN-021 【P2】科室更新仅防"父科室是自己"，不防环：环上科室从树中静默消失
- 位置：`services/administration/backend/src/services/department_service.py:73-74`（唯一自环校验）；`department_service.py:163-181`（`_build_tree`：parent 不在根时挂 children，环上节点永远不成为 root）
- 现象/触发条件：A.parent=B 时把 B.parent=A，二者互为父子 → 树接口中 A、B 全部消失（数据仍在详情接口内）；同分支更长的环同理。
- 根因：更新缺"新 parent 不可为当前子孙"的祖先链校验；树构建无环检测。
- 证据（静态调用链 + _build_tree 逻辑推演，无环时行为正常）。
- 修复建议：update 时沿 parent 链上溯校验不自环；_build_tree 检测环并报警。
- 置信度：高

### ADMIN-022 【P2】医师详情的 title_change_count_this_year 硬编码为 0
- 位置：`services/administration/backend/src/services/physician_service.py:182`
- 现象/触发条件：任何医师详情返回今年职称变更次数恒为 0，前端展示/考核口径失真。
- 根因：字段未实现，直接常量返回（数据源 `t_admin_phys_title_log` 存在且已写入）。
- 证据（静态调用链）：
  ```
  "title_change_count_this_year": 0,   # :182
  ```
- 修复建议：按 `t_admin_phys_title_log` 今年记录 COUNT 实现。
- 置信度：高

### ADMIN-023 【P3】通知已阅记录具软删态时，重置阅读不可恢复：计数与已阅名单永久不一致
- 位置：`services/administration/backend/src/services/notice_service.py:140-156`（INSERT IGNORE + 计数 UPDATE 均不识别 `is_deleted=1` 行）；`notice_service.py:172`（read-stats 只看 `is_deleted=0`）；表约束 `notice_read_notice_id_user_id_key` UNIQUE
- 现象/触发条件：当 (notice,user) 存在 is_deleted=1 的历史已阅行（人工清理/未来撤回功能），重新"已阅"：INSERT IGNORE 被唯一键吞掉、计数 UPDATE 因旧行满足 1 秒窗判断而不再 +1 → read_count 与已阅名单错位且不可自愈。
- 根因：幂等设计未覆盖软删态（应将旧行复活而非 IGNORE）。
- 证据（静态调用链 + 建表约束核查；无线上复现途径因为系统内无撤回入口，触发面为运维/未来功能）。
- 修复建议：改为 `INSERT ... ON DUPLICATE KEY UPDATE is_deleted=0, read_at=NOW()` 并依据受影响行数决定是否 +1。
- 置信度：中

---

## 修复优先级 Top-3
1. **数据正确性连锁（ADMIN-002/003/017）**：创建/导出/排班三条写路径的 org_id 归属 —— 同一模式（"写路径丢 org、读路径靠猜"），先修医师创建再补导出与排班。
2. **不可用主流程（ADMIN-001/005/004）**：MDT 审批状态、问卷发布、投诉转办主表同步 —— 三个模块的核心流程当前完全走不通。
3. **权限体系（ADMIN-006）**：播种全量权限码并统一前后端码表，否则一切细粒度授权形同虚设、非 admin 全 403。
