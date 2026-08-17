"""ywjg_common：YWJG 后端共享库。

子模块（按需导入，避免未使用依赖在 import 期报错）：
- ywjg_common.config       Settings / init_settings / get_settings
- ywjg_common.database     Database / create_database
- ywjg_common.security     AES-256-GCM / bcrypt / JWT / 脱敏
- ywjg_common.redis_client RedisClient / redis_client
- ywjg_common.migration    数据库迁移 Runner（V<n>__desc.sql + schema_migrations 表）
"""
__version__ = "0.2.0"
