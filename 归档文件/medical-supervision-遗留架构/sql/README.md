# SQL 初始化说明

## 执行顺序

按文件编号顺序执行：

```bash
# 首次执行（需要 postgres 用户）
bash ../scripts/init-db.sh

# 或手动执行
psql -U postgres -f 01-database.sql
psql -U postgres -d medical_supervision -f 02-tables.sql
psql -U postgres -d medical_supervision -f 03-views.sql
psql -U postgres -d medical_supervision -f 04-functions.sql
psql -U postgres -d medical_supervision -f 05-triggers.sql
psql -U postgres -d medical_supervision -f 06-seed-data.sql
```

## 文件说明

| 文件 | 用途 |
|------|------|
| 01-database.sql | 创建数据库与用户 |
| 02-tables.sql | 表结构定义（含索引） |
| 03-views.sql | 视图（医师综合信息、科室统计） |
| 04-functions.sql | 函数（工号生成、状态变更） |
| 05-triggers.sql | 触发器（updated_at 自动维护、审计日志） |
| 06-seed-data.sql | 种子数据（角色、权限、科室、管理员） |
