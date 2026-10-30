-- V5: 等级评审得分表补唯一键（P0-E：INSERT ... ON DUPLICATE KEY UPDATE 此前永不触发）
--
-- 唯一键选型说明（以代码实际查询为准）：
--   accreditation_service 的 get_overview / get_section_indicators / update_score
--   均仅按 indicator_id 关联与写入评分行，department_id 列从不参与评分读写（恒 NULL），
--   业务上同一指标只有一行最新评分，故唯一键为 (indicator_id)，不含 department_id。
--
-- 执行顺序：
--   1) 物理删除全部软删行（软删行若保留会占用唯一键槽位，导致后续 upsert 复活失败）；
--   2) 每个 indicator_id 保留 updated_at 最新（并列时 id 最大）一行，其余重复评分行
--      物理删除（评分行为可重建数据，物理删避免唯一键与软删的占位冲突）；
--   3) 追加唯一键 uk_acc_score_indicator (indicator_id)。
-- 三段均有存在性守卫，可安全重放。

-- 1) 清理软删行
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.COLUMNS
     WHERE table_schema = 'quota'
       AND table_name = 't_quota_acc_score'
       AND column_name = 'is_deleted') > 0,
    'DELETE FROM `quota`.`t_quota_acc_score` WHERE is_deleted = 1',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- 2) 按 indicator_id 去重：保留 updated_at 最新（并列取 id 更大）一行，其余物理删除
-- 注意：迁移会话无默认库（DATABASE() 为 NULL），多表 DELETE 的别名解析依赖默认库会报
-- 1046，故用单表 DELETE + 派生表（全限定）实现，语义等价于自连接删被超越行。
DELETE FROM `quota`.`t_quota_acc_score`
WHERE id IN (
    SELECT del_id FROM (
        SELECT s.id AS del_id
        FROM `quota`.`t_quota_acc_score` s
        JOIN `quota`.`t_quota_acc_score` keep_row
          ON keep_row.indicator_id = s.indicator_id
         AND keep_row.is_deleted = 0
         AND s.is_deleted = 0
         AND (keep_row.updated_at > s.updated_at
              OR (keep_row.updated_at = s.updated_at AND keep_row.id > s.id))
    ) del
);

-- 3) 唯一键（存在性守卫，可重放）
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
     WHERE table_schema = 'quota'
       AND table_name = 't_quota_acc_score'
       AND index_name = 'uk_acc_score_indicator') > 0,
    'SELECT 1',
    'ALTER TABLE `quota`.`t_quota_acc_score` ADD UNIQUE KEY `uk_acc_score_indicator` (`indicator_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
