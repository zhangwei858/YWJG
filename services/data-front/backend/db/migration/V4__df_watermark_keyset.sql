-- data-front 同步引擎修复配套 DDL 尾迁移（B7 批，2026-10-23）
-- 目的（DF-002：增量水位漏数的三个成因里，只有"游标缺一半"必须靠表结构解决）：
--   1. df_watermark.watermark_pk：keyset（游标式）分页需要 (水位列, 唯一键列) 两半。
--      原实现只存 watermark_value，同一水位值（例如同一 UPDATE_DATE 下几十条病案）跨页时，
--      OFFSET 翻页 + `wm > :v` 会把"等于当前水位但落在下一页"的行永久跳过；推进到 (wm, pk)
--      复合游标后，`wm > :v OR (wm = :v AND pk > :p)` 每行恰好拉取一次。
--   2. df_watermark.watermark_value 原本就是 TEXT，这里不改类型：值按源列类型在应用层
--      还原成日期/数值绑定变量（DF-002 的"字典序比较"归应用层修）。
--
-- 约定：不修改任何已应用版本（校验和不可变），存量环境靠本文件补齐；语句全部幂等可重放。

USE `datafront`;
SET time_zone = '+08:00';

-- ==== 1. df_watermark.watermark_pk（复合游标的右半）====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'datafront' AND table_name = 'df_watermark'
        AND column_name = 'watermark_pk') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_watermark` ADD COLUMN `watermark_pk` TEXT NULL COMMENT ''复合游标右半：与水位等值时的唯一键值（keyset 分页 tie-breaker）''');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
