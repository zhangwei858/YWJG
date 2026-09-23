-- 物化视图 mv_quality_trend_monthly 的 MySQL 替代方案
--
-- MySQL 没有物化视图，也没有 REFRESH MATERIALIZED VIEW CONCURRENTLY。这里落成真实表，
-- 并用 sp_refresh_mv_quality_trend_monthly() 做"全量重算 + 原子改名"：
-- 先建 _new 影子表灌数据，再 RENAME TABLE 一次交换，读方看到的始终是完整快照，
-- 语义上等价于 PG 的 CONCURRENTLY 刷新（不阻塞查询）。
--
-- 归属仍记在 public（与 PG 库内 schema 一一对应），quota 服务查询需写成
-- `public`.`mv_quality_trend_monthly`。
-- 存储过程内不便依赖"当前库"（例程会切换默认库，且 MySQL 禁止在例程里 USE），
-- 因此影子表一律显式写成 `public`.`...`。
-- @object: public.mv_quality_trend_monthly
CREATE TABLE IF NOT EXISTS `public`.`mv_quality_trend_monthly` (
  `indicator_code` VARCHAR(32) NOT NULL COMMENT 'indicator编码',
  `dept_id` BIGINT NULL COMMENT 'deptID',
  `month` DATE NOT NULL COMMENT '统计月份（当月 1 号）',
  `avg_value` DECIMAL(20,6) NULL COMMENT '月度均值',
  `max_value` DECIMAL(20,6) NULL COMMENT '月度最大值',
  `min_value` DECIMAL(20,6) NULL COMMENT '月度最小值',
  -- 对应 PG 的 idx_mv_quality_trend_unique：物化视图无主键，唯一键即行标识
  UNIQUE KEY `idx_mv_quality_trend_unique` (`indicator_code`, `dept_id`, `month`)
) ENGINE=InnoDB COMMENT='物化视图替代：质量指标月度趋势（预聚合 quota.t_quota_qc_data）';

-- @object: public.sp_refresh_mv_quality_trend_monthly
DROP PROCEDURE IF EXISTS `public`.`sp_refresh_mv_quality_trend_monthly`;
DELIMITER //
CREATE PROCEDURE `public`.`sp_refresh_mv_quality_trend_monthly`()
BEGIN
    -- 月截断：PG 用 date_trunc('month', x)。MySQL 的 MAKEDATE(y, n) 里 n 是"年第几天"，
    -- 用它做月截断会得到 1 月 9 号这类错值，必须走 DATE_FORMAT + CAST。
    DROP TABLE IF EXISTS `public`.`mv_quality_trend_monthly_new`;
    CREATE TABLE `public`.`mv_quality_trend_monthly_new` LIKE `public`.`mv_quality_trend_monthly`;
    INSERT INTO `public`.`mv_quality_trend_monthly_new`
        (`indicator_code`, `dept_id`, `month`, `avg_value`, `max_value`, `min_value`)
    SELECT qd.`indicator_code`,
           qd.`dept_id`,
           CAST(DATE_FORMAT(qd.`period_start`, '%Y-%m-01') AS DATE) AS `month`,
           AVG(qd.`value`), MAX(qd.`value`), MIN(qd.`value`)
      FROM `quota`.`t_quota_qc_data` qd
     WHERE COALESCE(qd.`is_deleted`, 0) = 0
     GROUP BY qd.`indicator_code`, qd.`dept_id`,
              CAST(DATE_FORMAT(qd.`period_start`, '%Y-%m-01') AS DATE);
    DROP TABLE IF EXISTS `public`.`mv_quality_trend_monthly_old`;
    RENAME TABLE `public`.`mv_quality_trend_monthly` TO `public`.`mv_quality_trend_monthly_old`,
                 `public`.`mv_quality_trend_monthly_new` TO `public`.`mv_quality_trend_monthly`;
    DROP TABLE IF EXISTS `public`.`mv_quality_trend_monthly_old`;
END //
DELIMITER ;
