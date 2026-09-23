# 数据库备份与恢复

适用：Docker 部署（`docker-compose.infra.yml`，容器 `med-mysql`，MySQL 8.0）。
本项目按业务域拆成 `public / admin / quota / drg / datafront` 五个库，备份与恢复都一次带走五个库。

## 组成

| 组件 | 位置 | 说明 |
|------|------|------|
| 定时备份脚本 | `deploy/backup/backup.sh` | `mysqldump --single-transaction --routines --triggers` + gzip，保留 14 天 |
| 恢复脚本 | `deploy/backup/restore.sh` | 覆盖式恢复（备份里含 `DROP DATABASE`/`CREATE DATABASE`），支持 .gz 与纯文本 |
| 审计分区滚动 | `tools/mysql-migration/audit_partitions.py` | `audit_log` 月分区补建（MySQL 分区不会自动扩展） |
| 备份产物 | `deploy/backup/dumps/` | `ywjg_YYYYMMDD_HHMMSS.sql.gz` |

两个脚本的凭据都取自根目录 `env.conf`（`DB_USER` / `DB_PASSWORD`），口令通过 `MYSQL_PWD`
传入容器，不出现在命令行与进程列表里。可用环境变量覆盖：`MYSQL_CONTAINER` / `BACKUP_DIR` / `KEEP_DAYS` / `DB_DOMAINS` / `ENV_CONF`。

## 一、启用定时备份（主机 cron）

```bash
crontab -e
# 每天凌晨 2:30 全量逻辑备份，日志追加到 backup.log
30 2 * * * /path/to/YWJG/deploy/backup/backup.sh >> /path/to/YWJG/deploy/backup/backup.log 2>&1
# 每月 28 日 01:00 补建 audit_log 未来分区（缺分区时退出码 1，便于报警）
0 1 28 * * cd /path/to/YWJG && python3 tools/mysql-migration/audit_partitions.py --apply >> deploy/backup/backup.log 2>&1
```

手动立即备份：

```bash
cd deploy/backup && ./backup.sh
```

产物校验（gzip 完整性 + 结构抽查）：

```bash
gzip -t dumps/ywjg_<时间戳>.sql.gz && echo OK
zcat dumps/ywjg_<时间戳>.sql.gz | grep -c "^CREATE TABLE"      # 应与五个域库的表数量同级（百级以上）
zcat dumps/ywjg_<时间戳>.sql.gz | grep -m5 "^CREATE DATABASE"  # 五个 CREATE DATABASE 都在
```

## 二、恢复（整库快照回滚）

```bash
cd deploy/backup && ./restore.sh dumps/ywjg_20260922_023001.sql.gz
```

- 执行前要求输入 `yes` 二次确认——备份里带 `--add-drop-database`，恢复即覆盖五个库的现有数据。
- 必须用**同一个 `DB_USER`** 恢复：例程与触发器的 `DEFINER` 是该账号，换账号会报 1227（权限不足）。
- 恢复后重启各服务后端，并抽查关键页面；`schema_migrations_*` 历史表也在备份里，Runner 不会重放已登记版本。

## 三、时间点恢复（PITR）

**当前未编排。** `backup.sh` 没有记录 binlog 位点（`--source-data`），因此只能回到快照时刻。
需要 PITR 时按下面补一次改造，并确认 `binlog_expire_logs_seconds` 覆盖到备份间隔：

1. `backup.sh` 的 mysqldump 增加 `--source-data=2 --single-transaction`（位点会写进备份文件头注释）。
2. 恢复快照后，用 `mysqlbinlog` 从该位点回放到目标时间：

   ```bash
   mysqlbinlog --start-position=<位点> --stop-datetime='2026-09-22 15:30:00' \
     /var/lib/mysql/binlog.* | docker exec -i med-mysql mysql -u "$DB_USER" -p"$DB_PASSWORD"
   ```

3. 容器内 binlog 在数据卷 `mysql_data` 下（`SHOW BINARY LOGS;` 查看清单），异地留存需一并纳入。

## 四、验证备份有效性（建议每月一次）

```bash
# 恢复到临时容器，比对表数量与关键表行数
docker run -d --name ywjg-restore-check -e MYSQL_ROOT_PASSWORD=check mysql:8.0
# 等就绪后：zcat dumps/<文件>.sql.gz | docker exec -i ywjg-restore-check mysql -uroot -pcheck
docker exec ywjg-restore-check mysql -uroot -pcheck -e \
  "SELECT table_schema, COUNT(*) FROM information_schema.tables WHERE table_type='BASE TABLE' GROUP BY table_schema;"
docker rm -f ywjg-restore-check
```

## 注意

- `dumps/` 与 `mysql_data` 卷都要纳入异地/离线存储；只留主机一份等于没有备份。
- `env.conf` 含数据库口令，备份主机访问权限需收紧（`chmod 600 env.conf`）。
- 备份不含 `--events`：本项目没有 MySQL 定时事件，同步任务由应用侧调度器驱动。
