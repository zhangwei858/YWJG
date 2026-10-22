# administration 复核状态台账（2026-10-22 复核阶段）

> 复核方式：只读。以 B4 fix-log（`fix-log/administration-fix.md`）声明为索引，逐条读当前 `services/administration/**` 代码 + `git diff @50eca8b` + 本服务新增迁移 V4/V5；live 仅执行 GET / SELECT（8004 + MySQL med_admin）。POST/PATCH/DELETE 类修复不做 live 复跑，按代码路径判定并注明。
> 迁移登记实况（SELECT `public.schema_migrations_administration`）= 1,2,4,5；`public.institution` 无 id=1（与 uaca 侧数据事实相关）。
> 权限码事实（live SELECT）：`public.sys_permission` 现有 **111 行**（uaca-pre V4 已播种并应用），其中 `t_admin%` 22 行；`training%` 仅 7 行（read/create/delete/update/enroll/start/submit），**无 `training:question:manage`**。

## 汇总

| 状态 | 计数 | 编号 |
|---|---|---|
| 复核通过 | 19 | ADMIN-001 002 003 004 005 006(前端码表部分) 007 008 009 010 011 012 014 015 017 019 020 021 022 |
| 声明已修(未复核) | 0 | — |
| 复核不符 | 0 | — |
| 未修 | 2 | ADMIN-013 023 |
| 延后-其他批 | 0 | —（ADMIN-006 播种残余属 B3，但该条主体已按"部分完成"计入复核通过，残余登记在待办 T-1） |
| 延后-产品 | 2 | ADMIN-016 018 |

合计 19 + 0 + 0 + 2 + 0 + 2 = **23**。
另有 1 条**台账缺记**：ADMIN-020 在 fix-log 的"已修复"与"未修复项与原因"中均未出现，实际代码已修（见逐条表）。

## 逐条状态表

| 编号 | 级别 | 标题(短) | 状态 | 复核依据 |
|---|---|---|---|---|
| ADMIN-001 | P0 | MDT 审批后回"待审批"、生命周期死锁 | 复核通过 | `mdt_service.py:116-119`：可审批态放宽为 `status in (0,1)`，`new_status = 3 if req.approved else 2`（已确认=3），complete 校验 3 由此可达。写路径未 live 复跑 |
| ADMIN-002 | P0 | 医师创建把 user_id 写进 org_id | 复核通过 | `physician_service.py:247` INSERT 第 19 参改传 `org_id`；V4 回填语句（`NOT EXISTS institution` 或 `org_id=created_by` 判坏行）。SELECT 实测 `t_admin_physician id=94 → org_id=1`（修前 9002），96/97 亦为 1 |
| ADMIN-003 | P0 | 医师导出漏机构过滤，跨机构泄露 | 复核通过 | `api/v1/physicians.py:76` → `export_physicians(q, user.org_id)`；`physician_service.py:484-487` 有 `AND (p.org_id=$1 OR p.org_id IS NULL)`。live：`GET /physicians` total=7 == `GET /physicians/export` xlsx 数据行 7（修前 6 vs 8） |
| ADMIN-004 | P0 | 投诉转办只写流水、主表不更新 | 复核通过 | `complaint_service.py:276-299`：同事务 `UPDATE t_admin_complaint SET dept_id/handler_id`，待登记(0)+指定处理人 → `status=1` 并 `assigned_at=COALESCE(assigned_at,NOW())`。写路径未复跑 |
| ADMIN-005 | P0 | 问卷无发布入口、提交永远 422 | 复核通过 | 新增 `survey_service.publish_survey`（校验草稿态/题目非空/题干非空/起止日期，`UPDATE status=1`）+ `api/v1/surveys.py:59-67 POST /{id}/publish`（`survey:create`）；前端 `api/survey.ts:112 publishSurvey`、`SatisfactionSurvey.vue:70,372-374` 发布按钮与确认 |
| ADMIN-006 | P0 | 权限码未播种 + 前后端码表不一致 | 复核通过(前端部分) | 码表统一已落地：`router/index.ts:24-63` 与 3 个 Sidebar、`PhysicianList.vue` 全部改为后端码；脚本比对：前端 36 码 ⊆ 后端 `require_permission` 81 码（差集为 0），后端 81 码 ⊆ uaca V4 播种 111 码，唯一例外见待办 T-1。播种部分本批未做（归 B3），现 B3 的 V4 已应用 → 仅缺 1 码 |
| ADMIN-007 | P1 | 新技术引用不存在列（详情/机构过滤 500） | 复核通过 | `new_tech_service.py:175-177` `approval_remark` 改读 `committee_opinion`（键名保留）；V4 给 `t_admin_new_tech` 补 `org_id` 列+索引并回填，list/create 接 `user.org_id`（:77-82, :45-62）。live `GET /new-tech/2` → 200、`GET /new-tech?page=1` → 200（修前均 500） |
| ADMIN-008 | P1 | 题库接口明文返回正确答案/解析 | 复核通过 | `training_service.py:454-472 _format_question(include_answer)`；`api/v1/training.py:94-95,107-108` 以 `user.is_admin or "training:question:manage" in user.permissions` 决定 `include_answer`。注：该码未播种 → 当前非 admin 管理者一律剥离（见待办 T-1/观察 O-1） |
| ADMIN-009 | P1 | 报名/考试 physician_id 语义错位（考后 404） | 复核通过 | 新增 `training_service.get_user_physician` + `_resolve_physician_id`（:255-266，未关联档案 → 422 明确文案）；`api/v1/training.py:165,177-181` start/submit 身份来源改 `sys_user.physician_id`；enroll 补医师存在性校验（:229-235） |
| ADMIN-010 | P1 | 同一报名可无限重复交卷刷分 | 复核通过 | `training_service.py:319-326`：submit 前查 `t_admin_train_exam WHERE enrollment_id=$1 AND passed=1` → 命中即 `ValidationError("该课程考试已通过，不能重复交卷")`；未及格可重考（未定次数上限，与声明一致） |
| ADMIN-011 | P1 | 排班重复创建抛裸 1062 500 | 复核通过 | `schedule_service.py:69-135`：create/update 事务内查 (physician,date,shift) 冲突 → `ConflictError` 409；软删行占用唯一键时 create 复活覆写、update 先清挡路软删行。注：update 的 `DELETE FROM t_admin_schedule` 物理删除软删行，与全库软删语义不完全一致（观察 O-2） |
| ADMIN-012 | P1 | 状态切换裸 SIGNAL 500、离职不吊销资质 | 复核通过 | `physician_service.py:335-365`：服务层预读状态，`2→1` → 422"离职医师不可直接变更为在职…"；置离职(2) 后同流程调 `credential_service.batch_revoke_by_physician`（1→3）。库中无在职医师有效资质 → 联动分支与 fix-log 一致仅静态核 |
| ADMIN-013 | P1 | 职称变更只有提交、无列表/审批 | 未修 | 属实：`api/v1/physicians.py` 路由清单仅 `POST /{id}/title-change`（:125-132），无 GET 列表/审批端点；`physician_service.create_title_change` 仍只写 log(status=0)。fix-log 归"新功能、工时未覆盖"→ 沿用（归属本单元 + 产品确认审批角色） |
| ADMIN-014 | P1 | 整改允许 1→3、状态 2 永不可达 | 复核通过 | 新增 `incident_service.dispatch`（1→2，:217-240）+ `api/v1/incidents.py:95-106 POST /{id}/dispatch`（`incident:investigate`）+ `schemas/quality.py:85 IncidentDispatch`；`rectify` 收紧为仅 status=2（:251-253）；前端 `api/quality.ts`、`IncidentList.vue` 按状态分列"派发整改/提交整改" |
| ADMIN-015 | P1 | 申请单号/会议号 COUNT 生成并发撞号 | 复核通过 | `new_tech_service._gen_apply_no` 改 `SELECT public.fn_nextval('admin.seq_new_tech_no')`（异常退避时间戳）；`committee_service.py:132-140` 事务内 `fn_nextval('admin.cm_meet_{id}')`；V4 序列种子 + V5 用存量最大流水回灌（防新旧方案撞号）。注：领取即占位，允许跳号不允许重号 |
| ADMIN-016 | P1 | 合理用药 count 无 JOIN、明细 INNER JOIN 丢行 | 延后-产品 | `drug_usage_service.py:107` 仍 `JOIN public.department d ON d.id=du.department_id AND d.is_deleted=0`，计数段（:88-102）仍不关联 → 与声明一致；`department_id=0 全院哨兵`的前端语义待产品定（迁移方案 LEFT JOIN + COALESCE '全院'） |
| ADMIN-017 | P1 | 排班写路径忽略 org_id、机构隔离失效 | 复核通过 | `schedule_service.py:78-96,120-133` INSERT 带 `org_id`、UPDATE `org_id = COALESCE(org_id,$10)`；`api/v1/schedules.py:59,70` 传 `user.org_id`；V4 回填 NULL 行。SELECT 实测 `t_admin_schedule` id 1/2/6 org_id 均 =1（修前线全部 NULL） |
| ADMIN-018 | P1 | 核心制度执行记录判重 TOCTOU、表无唯一键 | 延后-产品 | 属实且未动：`core_system_service.py:153-162` 仍是**事务外** `db.fetchrow(CORE_SYSTEM_EXEC_DUPLICATE_CHECK)` → `:161` 才开事务 INSERT；`t_admin_core_exec` 仍仅 PRIMARY KEY（V1 建表无 UNIQUE）。加唯一键会先撞存量同日同科重复行，清洗规则需产品定 → 沿用 fix-log 归类（详见待办 T-5） |
| ADMIN-019 | P2 | 资质统计看板无机构过滤 | 复核通过 | `credential_service.py:431-472 get_statistics(org_id)`：状态分布/类型分布/到期预警三查询统一 `(c.org_id=$1 OR c.org_id IS NULL)`；`api/v1/credentials.py:127` 传 `user.org_id`。live `GET /credentials/statistics` → 200（当前表空，全 0） |
| ADMIN-020 | P2 | 培训模块事务缺 set_user_context，审计无操作人 | 复核通过（**fix-log 未登记**） | `training_service.py` 现有 8 处 `set_user_context`（:33,81,118,135,178,205,244,349），覆盖课程增删改、题目增删改、报名、成绩插入（且 insert 改入事务）。B4 fix-log 的"已修复"与"未修复项与原因"均未提 ADMIN-020 → 属台账缺记，须补登（见待办 T-7） |
| ADMIN-021 | P2 | 科室更新不防环 | 复核通过 | `department_service.py:78-93`：沿新 parent 链上溯（带 seen 防已有环死循环），回到自身 → 422"不能将科室移动到其子科室之下…" |
| ADMIN-022 | P2 | 医师详情 title_change_count_this_year 恒 0 | 复核通过 | `physician_service.py:157-165` 按 `t_admin_phys_title_log` `YEAR(created_at)=YEAR(CURRENT_DATE) AND is_deleted=0` COUNT，`:193` 返回真实值 |
| ADMIN-023 | P3 | 已阅记录软删态下重置不可恢复 | 未修 | 属实且未动：`notice_service.py:140-157` 仍 `INSERT IGNORE` + 计数 `NOT EXISTS(read_at < NOW()-1s)`，`read-stats` 仍只看 `is_deleted=0`（:172）；`notice_read_notice_id_user_id_key` UNIQUE 未改。fix-log 归"P3 + 无撤回入口 + 触碰已验证幂等逻辑"→ 沿用（本单元后续） |

## 待办清单（未修项 + 转呈项，注明归属）

**T-1【转呈项·B3 uaca-pre】ADMIN-006 前端权限码表与 uaca V4 播种码对齐（只登记，未修）**
- 比对口径与结果（脚本 + live SELECT）：
  - 前端 administration 使用码 **36** 个（`router/index.ts` 的 `meta.perm` + 3 个 Sidebar + `PhysicianList.vue`），全部 ⊆ 后端 `require_permission` 实际引用的 **81** 个码（`前端 − 后端 = ∅`）→ B4 声明的"码表统一"**复核属实**。
  - uaca-pre `V4__seed_platform_permissions.sql` 播种 **111** 码，覆盖全部 81 个后端码，**唯一缺失：`training:question:manage`**（B4 为 ADMIN-008 新增的题库答案可见权，fix-log 已明确"请 B3 播种"）。
  - 库侧实测：`sys_permission` = 111 行（V4 已应用，`schema_migrations_uaca_pre` = 1,2,3,4），`training%` 仅 7 行、无 `manage`；含 `t_admin%` 22 行。
- 待办：B3 在 V4（或新增 V5）补 `training:question:manage` 播种并授予"题库管理/培训管理"角色；否则该权限对非 admin 永久不可得。
- 归属：B3（uaca-pre 平台权限播种批）。

**T-2【转呈项·判定为误报】`reports/get-endpoint-scan.json` 遗留 1 条 administration `/api/v1/admin/physicians/export` "200 但非 JSON"**
- 判定：**Excel 二进制，非契约缺陷（扫描器误报）**。证据：`api/v1/physicians.py:76-82` 返回 `StreamingResponse(io.BytesIO(file_bytes), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")`，`physician_service.py:507+` 用 `openpyxl.Workbook` 生成；live `curl` → HTTP 200、`content-type` 同上、5543 字节、解 zip 后 `sheet1.xml` 8 行（1 表头 + 7 数据，与 list total=7 一致，顺证 ADMIN-003）；前端 `views/PhysicianList.vue:215` 以 `request.get('/physicians/export', {responseType:'blob'})` 正确按二进制流消费。`structure_issues` 以"能否 JSON 解析"判定，故对该下载型端点必然误报。
- 待办：qa-tests 扫描器对文件流端点（xlsx/csv/PDF）按 `content-type` 或声明的 `binary` 标记豁免校验；登记归属 **B8/测试工具**，不计入 administration 缺陷。

**T-3【本单元·新功能】ADMIN-013 职称变更列表 + 审批闭环**（GET 列表 / approve-reject 接口、通过时同事务更新 `t_admin_physician.title_*`、前端审批页）；需产品确认审批角色与权限码（`t_admin_physician:title:change` 已在 V4 播种，可用）。

**T-4【延后-产品】ADMIN-016 合理用药列表口径**：`department_id=0` 全院哨兵的前端筛选语义确认后，改 LEFT JOIN + `COALESCE(dept_name,'全院')`，并使 count 与明细同 JOIN（参照 `qc_alerts_service.py:37` 口径）。归属：产品口径 → 本单元实现。

**T-5【延后-产品 + 迁移批】ADMIN-018 核心制度执行记录 TOCTOU**：当前仍是事务外查重（`core_system_service.py:153-162`）+ 事务内 INSERT，`t_admin_core_exec` 无唯一键。需先定存量同日同科重复行的清洗规则，再由迁移批加 `UNIQUE(system_config_id, exec_dept_id, exec_date, is_deleted)`，本单元把 1062 映射 409。

**T-6【本单元·P3】ADMIN-023**：`INSERT … ON DUPLICATE KEY UPDATE is_deleted=0, read_at=NOW()` 并按受影响行数决定 +1（改动触碰已验证的幂等计数逻辑，建议在通知撤回类功能立项时一并做回归）。

**T-7【台账补登】ADMIN-020**：实际已修但 B4 fix-log 未登记 → 请 B4/总收口在 fix-log"已修复"段补一条（文件 `training_service.py`，8 处 `set_user_context`），避免后续批次重复劳动或误判未修。

**观察项（不改变状态，供收口参考）**
- O-1：ADMIN-008 的可见权依赖未播种的 `training:question:manage`，在 T-1 完成前"非 admin 的题库管理者"无法回显答案，功能上等价于仅 admin 可编辑题库。
- O-2：ADMIN-011 的 update 分支对挡路软删行执行**物理 DELETE**（`schedule_service.py:120-124`），与库内统一软删语义不一致；ADMIN-015 的 `fn_nextval` 允许跳号（fix-log 已声明）。
- O-3（已闭·A0）：跨批回归风险 —— B3 于 10:48 重建 `public.sp_audit_log` 后，INSERT 列不再包含 `request_url/request_method`，且只读 `@app_ip/@app_user_agent/@app_role`。administration 各 service 仅调用 `set_user_context`（写 `@app_user_id/@app_user_name/@app_module`），故 ADMIN-020 修复后的审计"操作人"仍有效，但**请求上下文四元组对所有服务重新变空**（详见 `status/cooperation-main.md` 待办 T-7 与 CM-010 复核不符）。A0 收口后本服务零改动即受益：`main.py` 挂共享 `AuditContextMiddleware` + `set_user_context` 写满八项。live `PUT :8004/api/v1/admin/departments/901` → 审计行 `user_role=admin / request_method=PUT / request_url=http://127.0.0.1:8004/… / request_ip=127.0.0.1 / user_agent=qaA0-admin` 五列全非空。
