-- =====================================================
-- 迁移脚本：为审计日志表添加 is_deleted 列（含分区）
-- =====================================================

-- 向父表和所有分区添加 is_deleted 列
ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS is_deleted SMALLINT DEFAULT 0;
ALTER TABLE audit_log_p202608 ADD COLUMN IF NOT EXISTS is_deleted SMALLINT DEFAULT 0;
ALTER TABLE audit_log_p202609 ADD COLUMN IF NOT EXISTS is_deleted SMALLINT DEFAULT 0;
ALTER TABLE audit_log_pmax ADD COLUMN IF NOT EXISTS is_deleted SMALLINT DEFAULT 0;
