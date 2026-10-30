"""ywjg_common.auth：跨服务收敛的共享认证实现。

原 administration / bern-drg / quota / cooperation-main 四服务的
api/v1/login.py、services/auth_service.py、services/user_service.py、
schemas/login.py 逐字节相同（cooperation-main 仅差 `public`.` 限定，
统一为限定写法后语义不变），一并收敛到本包（整改约定 2.4 V-4）。

模块划分：
- schemas       LoginRequest / UserInfo / LoginResponse / RefreshRequest / RefreshResponse
- deps          configure()：注入服务局部依赖（db / redis / 异常类 / settings_getter 等）
- auth_service  login / refresh / logout / get_current_user_info
- user_service  build_user_info / list_users / get_user（只读）
- login_router  build_login_router()：/auth 路由工厂
- blacklist     assert_jti_not_blacklisted()：登出黑名单消费（各服务 get_current_user 接入）
- audit_service list_audit_logs（public.audit_log，owner=uaca-pre，只读）
- audit_router  build_audit_logs_router()：/audit-logs 路由工厂

约定：
- 本包任何模块不得 import services/* 的代码；服务局部依赖一律经 configure() 注入。
- 跨域 SQL 统一写 `public`.`表名` 限定（MySQL 无 search_path，见约定 3.1）。
- 参数占位符保持 $n 风格，由 ywjg_common.sqlbind 逐参数转 %s 绑定，不得改写。
"""
