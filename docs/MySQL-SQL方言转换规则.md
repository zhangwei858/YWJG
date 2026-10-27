# MySQL SQL 方言转换规则（服务层）

> 适用范围：`services/*/backend/src/**/*.py` 里所有原生 SQL 与 Python 侧调用写法。
> 迁移脚本（`db/migration/`、`db/migration_pg/`）由 `tools/mysql-migration/` 生成，**不要手改**。
> 本文里的每一条都在本机 MySQL 8.0.28 上实测过，标注"实测"的是结论来源。

## 一、运行前提（决定写法的地基）

1. 驱动是 **aiomysql**，`$n` 编号占位符由 `ywjg_common.sqlbind.bind()` 渲染成 **字面量**后才发给服务端：
   `None→NULL`、`True/False→1/0`、`date→'YYYY-MM-DD'`、`datetime→'YYYY-MM-DD HH:MM:SS.mmm'`（带时区的入参先折算成 +08:00 再去掉 tzinfo）、`list/dict→JSON 文本`。
   所以：**PG 里为参数类型推断加的 `::` 全部可以删掉**。
2. 会话固定 `time_zone='+08:00'`，`DATETIME(3)` 存本地时间；`NOW()`/`CURRENT_TIMESTAMP` 与写入值同区。
   会话 `collation_connection` 固定为 `utf8mb4_0900_ai_ci`（与所有建表一致）：PyMySQL 默认给
   `utf8mb4_general_ci`，两者混用会在 `UNION`/`LIKE` 上报 `Illegal mix of collations`，
   所以统一在 `SESSION_INIT_SQL` 里定死，字面量、`CAST(NULL AS CHAR)`、`JSON_TABLE` 列都不用再逐处加 `COLLATE`。
3. 会话 `sql_mode` 含 `PIPES_AS_CONCAT` → `||` 仍是字符串拼接（PG 语义），**不必**逐处改成 `CONCAT()`；
   **不含** `ONLY_FULL_GROUP_BY` → PG 风格的 `GROUP BY` 不会报错。
4. 行结果是 dict（DictCursor），JSON 列由 `decode_json_fields` 还原成 list/dict；TINYINT(1)/SMALLINT 读出来是 **int**，需要布尔语义时 Python 侧显式 `== 1` 或 `bool(x)`。
5. 没有 `search_path`。每个服务的默认库：
   uaca-pre / cooperation-main → `public`，administration → `admin`，quota → `quota`，bern-drg → `drg`，data-front → `datafront`。
   **本域表可以裸写；跨域表必须显式限定**（`FROM \`public\`.\`sys_user\``）。
   域库归属（实测 information_schema 落地结果）：
   - `public`：`sys_user, sys_role, sys_permission, sys_role_permission, sys_config, department, dict_item, institution, audit_log, mv_quality_trend_monthly, ywjg_sequence`
   - `admin`：`t_admin_*`（43 张，含 `t_admin_physician`）
   - `quota`：`t_quota_*`、`ph_assessment_*`
   - `drg`：`t_drg_*` + 视图 `v_drg_mr_wide`、**`medical_record_fact`**（病案宽视图，quota 侧引用要写 `drg`.`medical_record_fact`）
   - `datafront`：`df_*`、`ods_*`
6. 标识符引用用反引号。双引号在 MySQL 里是**字符串**，PG 写法的 `mr."出院科别"` 必须换成 `` mr.`出院科别` ``。

## 二、逐条替换表

| PG 写法 | MySQL 写法 | 备注 |
| --- | --- | --- |
| `ILIKE` / `NOT ILIKE` | `LIKE` / `NOT LIKE` | 排序规则 `utf8mb4_0900_ai_ci` 已大小写不敏感（实测 `'ABC' LIKE 'abc' = 1`） |
| `x::text` / `::varchar(n)` | 直接删；必要时 `CAST(x AS CHAR)` | 拼接/比较场景隐式转换即可 |
| `x::int` / `::bigint` | `CAST(x AS SIGNED)` | 源若是数字串先 `CAST(x AS DECIMAL(20,6))`：实测 `CAST('3.9' AS SIGNED)` 告警并截成 3 |
| `x::numeric` / `::decimal` | 直接删；`ROUND(AVG(x)::numeric,1)` → `ROUND(AVG(x),1)` | MySQL 聚合本来就是 DECIMAL |
| `x::date` / `::timestamp` | `DATE(x)` / `CAST(x AS DATETIME)` | |
| `x::boolean` | `x <> 0` | |
| `$1::text IS NULL` | `$1 IS NULL` | 绑 NULL 由 sqlbind 负责 |
| `INSERT ... RETURNING id` | 删 `RETURNING`，Python 用 `new_id = await db.insert(sql, *args)` | 内部取 `lastrowid` |
| `INSERT ... RETURNING *` | `db.insert()` 拿 id 后再 `SELECT` 回读 | |
| `ON CONFLICT ( cols) DO NOTHING` | `INSERT IGNORE INTO ...` | |
| `ON CONFLICT (c) DO UPDATE SET x = EXCLUDED.x` | `... ON DUPLICATE KEY UPDATE x = VALUES(x)` | 服务端有 deprecation 告警，功能正常 |
| `ON CONFLICT ... DO UPDATE ... RETURNING id` | `ON DUPLICATE KEY UPDATE id = LAST_INSERT_ID(id), ...` + `db.insert()` | 冲突更新也要拿到 id |
| `array_agg(x) FILTER (WHERE cond)` | `JSON_ARRAYAGG(CASE WHEN cond THEN x END)` | 实测 `JSON_ARRAYAGG` 把 NULL 收进数组（`["a", null, "b"]`）→ Python 侧过滤 `None` |
| `array_agg(x)` | `JSON_ARRAYAGG(x)` | 结果经 `decode_json_fields` 已是 list |
| `COUNT(*) FILTER (WHERE cond)` | `SUM(CASE WHEN cond THEN 1 ELSE 0 END)` | 全 NULL 组时返回 NULL，外面套 `COALESCE(...,0)` |
| `SUM/AVG/MAX/MIN(y) FILTER (WHERE cond)` | 同函数 `(CASE WHEN cond THEN y END)` | |
| `SELECT DISTINCT ON (k) ...` | 子查询 `ROW_NUMBER() OVER (PARTITION BY k ORDER BY ...) rn` + 外层 `WHERE rn = 1` | |
| `date_trunc('month', x)` | `CAST(DATE_FORMAT(x, '%Y-%m-01') AS DATE)` | **禁止** `MAKEDATE(YEAR(x), MONTH(x))`：第二参是"年第几天"，实测得到 `2026-01-09` |
| `date_trunc('day'/'year', x)` | `DATE(x)` / `MAKEDATE(YEAR(x), 1)` | |
| `CURRENT_DATE - ($3 \|\| ' months')::interval` | Python 先算截止日期，SQL 写 `>= $3` | MySQL 的 `INTERVAL` 数量不能是参数 |
| `INTERVAL '3 months'`（字面量） | `DATE_SUB(CURDATE(), INTERVAL 3 MONTH)` | |
| `to_char(ts,'YYYY-MM-DD')` | `DATE_FORMAT(ts,'%Y-%m-%d')` | 其余：`YYYY/MM/DD→%Y/%m/%d`、`YYYY-MM→%Y-%m`、`HH24:MI:SS→%H:%i:%s`、`Dy→%a`、`MS→%f` |
| `to_date(t,'YYYY/MM/DD')` | `STR_TO_DATE(t,'%Y/%m/%d')` | 分隔符不匹配时 MySQL 宽松解析（实测），不要依赖 |
| `x ~ 're'` / `x !~ 're'` | `x REGEXP 're'` / `x NOT REGEXP 're'` | **正则里的反斜杠必须在 SQL 文本里成对出现**：Python 源码写 `'\\\\.'` 或 raw 串 `r'\\.'`。实测单反斜杠时 `'12x5'` 会误命中 `^[0-9]+(\.[0-9]+)?$` |
| `EXISTS (SELECT 1 FROM unnest(string_to_array(s,',')) AS kw WHERE ...)` | `EXISTS (SELECT 1 FROM JSON_TABLE(CONCAT('["', REPLACE(s, ',', '","'), '"]'), '$[*]' COLUMNS(kw VARCHAR(128) PATH '$')) jt WHERE ...)` | 实测可用；关键词含空格时要 `TRIM(jt.kw)` |
| `unnest(string_to_array(s,','))` 做集合展开 | 同上 `JSON_TABLE` | 只判断成员用 `FIND_IN_SET(x, s)`（注意不 trim） |
| `LEFT JOIN LATERAL (子查询引用外层) t ON TRUE` | 改成 `LEFT JOIN (… GROUP BY key) t ON t.key = o.key`，或把聚合提到 CTE | MySQL 只支持 `LATERAL` 修饰派生表且限制多，统一改写 |
| `ORDER BY x NULLS LAST` | `ORDER BY (x IS NULL), x` | `NULLS FIRST` → `ORDER BY (x IS NOT NULL), x` |
| `BOOL_OR(x)` / `BOOL_AND(x)` | `MAX(x <> 0)` / `MIN(x <> 0)` | |
| `EXTRACT(YEAR FROM d)::int` | `YEAR(d)`（月 `MONTH(d)`、日 `DAY(d)`） | |
| `nextval('seq_xxx')` | `public.fn_nextval('seq_xxx')` | 见 `public.ywjg_sequence`；**没有 currval 对应物**，用到要单独说明 |
| `REFRESH MATERIALIZED VIEW CONCURRENTLY mv_quality_trend_monthly` | `CALL public.sp_refresh_mv_quality_trend_monthly()` | 读侧写 `` `public`.`mv_quality_trend_monthly` `` |
| `jsonb_*` | `JSON_*`；`->>` MySQL 原生支持 | |
| `text[]` / `ARRAY[...]` | CSV 文本列 + `FIND_IN_SET`/`JSON_TABLE`，或 JSON 列 | |
| `SERIAL`/`BIGSERIAL` | `BIGINT AUTO_INCREMENT`（仅迁移脚本层面） | |
| `LIMIT ALL` | 去掉 `LIMIT` | |
| `IS DISTINCT FROM` | `NOT (x <=> y)` | |
| `GROUP BY GROUPING SETS ((),(a),(b))` + `GROUPING(col)` | 每种分组各写一段 `SELECT`，用 `UNION ALL` 合并，并手工给一段常量 `0/1/2… AS gset`；未分组的维度写 `CAST(NULL AS CHAR) AS col` 对齐列，末尾 `ORDER BY gset, …` | MySQL 8.0 无 GROUPING SETS/GROUPING()。见 `medical_analytics_service.get_overview` |
| `WITH cte AS (…) INSERT INTO t …` | `INSERT INTO t (cols) WITH cte AS (…) SELECT …` | MySQL 的 `WITH` 不能放在 `INSERT` 之前，只能跟在 INSERT 头后面 |
| `LIMIT $2 OFFSET $1` | `LIMIT $1 OFFSET $2`（顺序必须 LIMIT 在前） | MySQL 不认 `OFFSET n LIMIT m` |
| `"identifier"`（PG 双引号标识符） | `` `identifier` `` | 服务端不开 `ANSI_QUOTES`；重点检查拼接进 `ORDER BY` 的列名 |
| `CROSS JOIN (VALUES (a,b),(c,d)) AS t(x,y)`（行构造器派生表） | `CROSS JOIN (SELECT a AS x, b AS y UNION ALL SELECT c, d) t` | MySQL 没有带列别名的 `VALUES` 派生表；列名必须写在第一个 `SELECT` 上 |

## 三、常见坑（改的时候必须想到）

1. `db.execute()` 返回的是 asyncpg 风格状态串（`'INSERT 0 12'` / `'UPDATE 3'`），**不要**再解析 `RETURNING`。
2. 空串与 NULL 在 MySQL 里不是一回事，但 `INSERT IGNORE` 会把"唯一键冲突"和"非空约束/枚举越界"一起吞掉——只在原脚本确实是 `DO NOTHING` 语义时使用。
3. `GROUP_CONCAT` 默认 1024 字节截断；需要长串改 `JSON_ARRAYAGG` 或调 `group_concat_max_len`。
4. `DATE_FORMAT` 返回字符串：与 `DATE` 列比较前先 `CAST(... AS DATE)`。
5. `LIKE` 拼接模糊匹配：`'%' || $1 || '%'` 可以，但 `$1` 里的 `%`/`_` 不会被转义——保持原 PG 行为即可，不要顺手加转义（会改变既有查询语义）。
6. 布尔入参：Python 传 `True` → 绑定成 `1`，写入 `TINYINT(1)` 正常；读出是 `int`，`row["is_deleted"] == 1`。
7. `COALESCE(d.dept_name, '科室' || x)` 一类表达式在 MySQL 里返回类型跟着列走，不需要再 `::varchar`。
8. 从仓库脚本重建的库**只有结构，没有业务数据**（科室/账号/医师都来自运行期录入）。凡是靠
   `(SELECT id FROM public.department ...)`、`WHERE username='user_admin'` 取依赖行的测试脚本，
   在空库上会拿到 NULL 并撞上非空约束——测试数据必须自带基准行（`qa-tests/seed_test_data.sql` 的 0b 段）。
   0b 段提供的账号是 `user_admin`（id 9002，角色 `admin`）：六个后端都用 `is_admin=(role_code=='admin')`
   绕过权限点校验，所以它不会撞 403，也不需要往 `sys_role_permission` 里灌授权。
   **仓库里不放任何可登录的口令或哈希**：0b 段落的是占位哈希，执行完种子用
   `QA_USER=user_admin QA_PASS=... python qa-tests/set_qa_password.py` 现算并写回。
   `seed_admin`(9001) 同为占位串，仅作为其他种子行的 `created_by` 外键目标。
   **该账号只属于测试库，生产必须删掉**；种子脚本自带实例守卫（见下方执行方式），
   误对生产库执行会直接报错回滚。
   项目里的运行期自建表只剩一处：data-front 自定义视图的目标表（`api/v1/views.py` 按
   `df_view_def` 现场建表）。CN-DRG 分组明细表 `drg.t_drg_cn_*` 原先也由 quota 的
   `seed_catalogs.py` 启动时 `CREATE TABLE IF NOT EXISTS`，MySQL 侧先收编进 quota V3、
   2026-09-23 起归属回归 owner（`services/bern-drg/backend/db/migration/V3__mysql_cn_drg_catalog_tables.sql`，
   quota 的 V3 因已应用而保留，两份逐字相同；`verify_baselines.py`
   仍按前缀白名单，因为 PG 脚本里没有定义这些表）。
9. **分区不会自己长**。PG 是声明式分区（`PARTITION OF` 建一张子表就生效），MySQL 的
   `PARTITION BY RANGE COLUMNS` 边界写死在 DDL 里；超出最大边界的数据**静默落进 `audit_log_pmax`**，
   不报错、只是分区裁剪失效。所以 `audit_log` 必须滚动补分区：安装时由
   `apply_baselines.py` 补一次，运行期每月跑
   `python3 tools/mysql-migration/audit_partitions.py --apply`（幂等，缺分区时退出码 1）。
10. `ON DUPLICATE KEY UPDATE col = VALUES(col)` 从 MySQL 8.0.20 起弃用（自检里会看到
    `'VALUES function' is deprecated` 告警，`tools/seed_drg_catalogs.py` 等若干处仍在用）。8.0 上行为不变，
    新写或改到的语句顺手换成行别名形式：`INSERT … VALUES (…) AS new ON DUPLICATE KEY UPDATE col = new.col`。
11. **`information_schema` 的列名在大写键上**。asyncpg 返回小写列名，MySQL 的
    `information_schema.columns` 等视图把列名报成 `COLUMN_NAME`/`TABLE_NAME`，DictCursor 直接把这个
    大写名当键——`row["table_name"]` 抛 KeyError（已踩过：data-front 的 `sql/views.py`、`sql/preview.py`）。
    凡读 `information_schema` 一律写显式小写别名：`SELECT table_name AS table_name, …`。
    自查：`grep -rn "FROM information_schema" --include='*.py' services/ -B3` 里出现的裸列名都要有别名。
12. **`INSERT IGNORE` 不是静默的**。每跳过一行 MySQL 回一条 1062，级别是 *Warning*（不是 Note，
    `SET SESSION sql_notes = 0` 关不掉）；aiomysql 见 `warning_count > 0` 就补一次 `SHOW WARNINGS`
    并 `warnings.warn`，等于每行多一个往返加一行日志。CN-DRG 目录 10.6 万行幂等重推过一遍，
    启动 3 分多钟、日志 19 MB。做法：先 `SELECT` 目标表的唯一键集合，只插缺失行，
    `INSERT IGNORE` 退化为并发兜底（见 `tools/seed_drg_catalogs.py` 的 `seed_cn_drg`）。PG 的
    `ON CONFLICT DO NOTHING` 一个警告都不发，所以这条坑只在 MySQL 侧存在。

## 四、改完之后怎么算过

```bash
# 1) 残留扫描：输出为空即通过（只剩解释性中文注释可以留）
grep -rnE 'ILIKE|::[a-z]+|RETURNING|ON CONFLICT|array_agg|FILTER *\( *WHERE|DISTINCT ON|date_trunc|LATERAL|unnest|NULLS (FIRST|LAST)|BOOL_(OR|AND)|to_char|to_date|REFRESH MATERIALIZED|nextval\(|GROUPING|LIMIT ALL|IS DISTINCT FROM' \
  --include='*.py' services/<svc>/backend/src

# 2) 导入自检（语法/名字错误会直接暴露）：六个服务全过
.venv/Scripts/python.exe -c "import sys; sys.path.insert(0,'services/<svc>/backend'); import src.main"

# 3) 静态 SQL 深度自检：AST 取出所有字面量 SQL，$n 换成 ? 后交给服务端 PREPARE（只解析不执行）
#    覆盖 500+ 条语句，报的是真实语法/列名/表名错误
.venv/Scripts/python.exe -u tools/mysql-migration/check_service_sql.py --show 40

# 4) 动态 SQL 运行时扫掠：按启发式参数把各服务只读函数真调一遍（f-string 拼接只有跑起来才暴露）
#    "SQL失败" 必须为 0；"业务异常" 是空库上的"记录不存在"，属预期
.venv/Scripts/python.exe -u tools/mysql-migration/sweep_read_paths.py --show 60

# 5) 库表落地自检：建表/索引/触发器/例程/审计链路/迁移历史 + 库表覆盖对账
.venv/Scripts/python.exe -u tools/mysql-migration/verify_baselines.py

# 6) 数据落地：启动期种子（quota 的绩效指标 + CN-DRG/手术目录 Excel）与 QA 种子
#    种子脚本带实例守卫：不带 --init-command 会引用不存在的表而整体回滚（防误跑生产库）
mysql --defaults-file="$HOME/.ywjg/mysql-client.cnf" --init-command="SET @QA_TEST_INSTANCE=1" < qa-tests/seed_test_data.sql
#    账号口令不入库：执行完用环境变量现算（缺 QA_USER/QA_PASS 直接退出 2）
QA_USER=user_admin QA_PASS='<本机测试口令>' .venv/Scripts/python.exe qa-tests/set_qa_password.py
#    跑完看脚本尾部的 13 项行数；再跑一遍 verify_baselines + sweep_read_paths（此时库里已有数据，
#    能覆盖空库上被"记录不存在"提前返回挡住的分支——"SQL失败"仍必须是 0）

# 7) 归属与跨库限定检查（纯静态、不连库；CI 的 mysql-selfcheck job 已串这一步）
.venv/Scripts/python.exe -u qa-tests/schema_check.py        # ERROR 必须为 0，KNOWN-VIOLATION 见约定 2.4

# 8) 审计分区滚动（干跑看缺哪几个月，加 --apply 才真建）
.venv/Scripts/python.exe -u tools/mysql-migration/audit_partitions.py
```

`check_service_sql.py` 与 `sweep_read_paths.py` 互补：前者看得到写死的 SQL，后者看得到拼接出来的 SQL；
两者都要求 `.venv`（有 aiomysql）且能连上本机 MySQL。跑起来会看到一条
`'VALUES function' is deprecated` 警告——`ON DUPLICATE KEY UPDATE x=VALUES(x)` 在 8.0.20+ 的告警，
不影响执行，等全部改完再统一换成 `AS new` 行别名写法。
