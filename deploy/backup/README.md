# 数据库备份与恢复

适用：Docker 部署（`docker-compose.infra.yml`，容器 `med-postgres`，PostgreSQL 16）。

## 组成

| 组件 | 位置 | 说明 |
|------|------|------|
| 定时备份脚本 | `deploy/backup/backup.sh` | `pg_dump -Fc` 自定义压缩格式，保留 14 天 |
| 恢复脚本 | `deploy/backup/restore.sh` | `pg_restore --clean --if-exists` 覆盖式恢复 |
| WAL 归档 | `docker-compose.infra.yml` | `archive_mode=on`，归档写入 `wal_archive` 卷，支持 PITR |
| 备份产物 | `deploy/backup/dumps/` | `medical_supervision_YYYYMMDD_HHMMSS.dump` |

## 一、启用定时备份（主机 cron）

```bash
crontab -e
# 每天凌晨 2:30 执行，日志追加到 backup.log
30 2 * * * /path/to/YWJG/deploy/backup/backup.sh >> /path/to/YWJG/deploy/backup/backup.log 2>&1
```

手动立即备份：

```bash
./backup.sh
```

脚本从根目录 `env.conf` 读取 `DB_USER` / `DB_NAME`，可通过环境变量覆盖
（`PG_CONTAINER` / `BACKUP_DIR` / `KEEP_DAYS`）。

## 二、从 dump 恢复（整库恢复）

```bash
./restore.sh dumps/medical_supervision_20260816_023000.dump
```

- 恢复前脚本会要求输入 `yes` 二次确认。
- `--clean --if-exists` 会先删除库中已有对象再重建，等于回到备份时刻。
- 恢复后建议重启各服务后端，并抽查关键页面。

## 三、时间点恢复（PITR，WAL 归档）

前提：`docker-compose.infra.yml` 已启用 WAL 归档（`archive_mode=on`，
归档目录为容器内 `/wal_archive`，对应卷 `wal_archive`）。

### 1. 做基础备份（base backup）

```bash
docker exec med-postgres pg_basebackup \
  -U "$DB_USER" -D /var/lib/postgresql/data_basebackup -Fp -Xs -P
docker run --rm -v <pg数据卷>:/from -v <目标备份目录>:/to alpine \
  cp -a /from/data_basebackup /to
```

（或在停机窗口直接备份 `pg_data` 卷。）

### 2. 恢复到指定时间点

1. 停服务后端与 PostgreSQL：

   ```bash
   docker compose -f docker-compose.infra.yml down
   ```

2. 用基础备份替换 `pg_data` 卷内容，清空其中的 `postmaster.pid`。

3. 在数据目录创建 `recovery.signal`，并添加（PostgreSQL 16 用
   `postgresql.auto.conf` 或 `postgresql.conf`）：

   ```
   restore_command = 'cp /wal_archive/%f %p'
   recovery_target_time = '2026-08-16 15:30:00+08'
   recovery_target_action = 'promote'
   ```

4. 启动 PostgreSQL，回放 WAL 至目标时间后自动提升为可写：

   ```bash
   docker compose -f docker-compose.infra.yml up -d
   ```

5. 验证数据后重启各服务后端。

## 四、验证备份有效性（建议每月一次）

```bash
# 起一个临时实例恢复验证
docker run --rm -v "$(pwd)/dumps:/dumps" postgres:16-alpine \
  pg_restore -U postgres -d /dev/null --list /dumps/<文件>.dump   # 校验归档可读
```

或恢复到临时库抽查表数量与关键记录。

## 注意

- 备份目录 `dumps/` 与 `wal_archive` 卷应纳入异地/离线存储策略。
- `env.conf` 含数据库口令，备份主机访问权限需收紧。
