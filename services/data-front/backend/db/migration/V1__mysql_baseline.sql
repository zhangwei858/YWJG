-- 由 tools/mysql-migration/ddl_convert.py 自动转换自 PostgreSQL DDL，源：
--   D:/代码库/YWJG/services/data-front/backend/db/migration_pg/V1__datafront_meta.sql
--   D:/代码库/YWJG/services/data-front/backend/db/migration_pg/V2__ods_tables.sql
-- 生成命令：D:/代码库/YWJG/tools/mysql-migration/ddl_convert.py D:/代码库/YWJG/services/data-front/backend/db/migration_pg/V1__datafront_meta.sql D:/代码库/YWJG/services/data-front/backend/db/migration_pg/V2__ods_tables.sql --out D:/代码库/YWJG/services/data-front/backend/db/migration --strict
-- 时区约定：DATETIME(3) 存 +08:00 本地时间，会话固定 time_zone='+08:00'
-- 外键一律在文件末尾以幂等 ALTER 追加；索引同理，可重复执行

USE `datafront`;
SET time_zone = '+08:00';

-- ==================== datafront.df_connection -- data-front 源库连接配置 ====================
CREATE TABLE IF NOT EXISTS `df_connection` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `conn_name` VARCHAR(100) NOT NULL,
  `db_type` VARCHAR(20) NOT NULL,
  `host` VARCHAR(255) NOT NULL,
  `port` INT NOT NULL,
  `service_name` VARCHAR(255) NOT NULL,
  `username` VARCHAR(128) NOT NULL,
  `password_enc` TEXT NOT NULL,
  `status` SMALLINT NOT NULL DEFAULT 1,
  `last_test_at` DATETIME(3) NULL,
  `last_test_ok` SMALLINT NULL,
  `last_test_msg` VARCHAR(500) NULL,
  `created_by` BIGINT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT 'data-front 源库连接配置';

-- ==================== datafront.df_view_def ====================
CREATE TABLE IF NOT EXISTS `df_view_def` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `view_code` VARCHAR(64) NOT NULL,
  `view_name` VARCHAR(200) NOT NULL,
  `source_conn_id` BIGINT NULL,
  `source_object` VARCHAR(128) NOT NULL,
  `category` VARCHAR(50) NULL,
  `sync_mode` VARCHAR(20) NOT NULL DEFAULT 'incremental',
  `uniq_field` VARCHAR(64) NULL,
  `relation_field` VARCHAR(64) NULL,
  `watermark_field` VARCHAR(64) NULL,
  `target_table` VARCHAR(64) NOT NULL,
  `status` VARCHAR(20) NOT NULL DEFAULT 'draft',
  `doc_ref` VARCHAR(255) NULL,
  `remark` VARCHAR(500) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY (`view_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.df_field_map ====================
CREATE TABLE IF NOT EXISTS `df_field_map` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `view_def_id` BIGINT NOT NULL,
  `seq` INT NOT NULL DEFAULT 0,
  `source_field` VARCHAR(128) NOT NULL,
  `source_type_raw` VARCHAR(64) NULL,
  `target_column` VARCHAR(64) NOT NULL,
  `target_type` VARCHAR(64) NULL,
  `transform_type` VARCHAR(20) NOT NULL DEFAULT 'direct',
  `value_map_id` BIGINT NULL,
  `required_yn` SMALLINT NOT NULL DEFAULT 0,
  `pk_yn` SMALLINT NOT NULL DEFAULT 0,
  `remark` VARCHAR(255) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.df_value_map ====================
CREATE TABLE IF NOT EXISTS `df_value_map` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `map_code` VARCHAR(64) NOT NULL,
  `source_value` VARCHAR(128) NOT NULL,
  `std_code` VARCHAR(64) NOT NULL,
  `std_name` VARCHAR(128) NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY (`map_code`, `source_value`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.df_sync_task ====================
CREATE TABLE IF NOT EXISTS `df_sync_task` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `task_code` VARCHAR(64) NOT NULL,
  `view_def_id` BIGINT NOT NULL,
  `cron_expr` VARCHAR(64) NOT NULL DEFAULT '0 2 * * *',
  `enabled` SMALLINT NOT NULL DEFAULT 1,
  `batch_size` INT NOT NULL DEFAULT 5000,
  `max_rows_per_run` INT NOT NULL DEFAULT 0,
  `overlap_policy` VARCHAR(10) NOT NULL DEFAULT 'skip',
  `priority` INT NOT NULL DEFAULT 5,
  `next_run_at` DATETIME(3) NULL,
  `last_run_at` DATETIME(3) NULL,
  `last_status` VARCHAR(20) NULL,
  `last_message` VARCHAR(500) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY (`task_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.df_consume_task ====================
CREATE TABLE IF NOT EXISTS `df_consume_task` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `task_code` VARCHAR(64) NOT NULL,
  `consumer_service` VARCHAR(32) NOT NULL,
  `task_name` VARCHAR(200) NOT NULL,
  `cron_expr` VARCHAR(64) NOT NULL DEFAULT '0 3 * * *',
  `enabled` SMALLINT NOT NULL DEFAULT 1,
  `depends_on_task_code` VARCHAR(64) NULL,
  `trigger_requested` SMALLINT NOT NULL DEFAULT 0,
  `next_run_at` DATETIME(3) NULL,
  `last_run_at` DATETIME(3) NULL,
  `last_status` VARCHAR(20) NULL,
  `last_message` VARCHAR(500) NULL,
  `rows_processed` BIGINT NOT NULL DEFAULT 0,
  `duration_ms` BIGINT NOT NULL DEFAULT 0,
  `version` BIGINT NOT NULL DEFAULT 0,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY (`task_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.df_watermark ====================
CREATE TABLE IF NOT EXISTS `df_watermark` (
  `view_def_id` BIGINT NOT NULL,
  `watermark_value` TEXT NULL,
  `watermark_at` DATETIME(3) NULL,
  `last_batch_id` BIGINT NULL,
  PRIMARY KEY (`view_def_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.df_batch ====================
CREATE TABLE IF NOT EXISTS `df_batch` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `task_type` VARCHAR(10) NOT NULL,
  `view_def_id` BIGINT NULL,
  `task_id` BIGINT NOT NULL,
  `trigger_type` VARCHAR(10) NOT NULL DEFAULT 'cron',
  `started_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `finished_at` DATETIME(3) NULL,
  `status` VARCHAR(20) NOT NULL DEFAULT 'running',
  `rows_scanned` BIGINT NOT NULL DEFAULT 0,
  `rows_upserted` BIGINT NOT NULL DEFAULT 0,
  `rows_revoked` BIGINT NOT NULL DEFAULT 0,
  `duration_ms` BIGINT NOT NULL DEFAULT 0,
  `error_summary` VARCHAR(2000) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.df_check_result ====================
CREATE TABLE IF NOT EXISTS `df_check_result` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `batch_id` BIGINT NOT NULL,
  `check_type` VARCHAR(32) NOT NULL,
  `passed` SMALLINT NOT NULL,
  `expect_value` VARCHAR(128) NULL,
  `actual_value` VARCHAR(128) NULL,
  `diff_detail_json` JSON NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.df_ddl_history ====================
CREATE TABLE IF NOT EXISTS `df_ddl_history` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `view_def_id` BIGINT NOT NULL,
  `target_table` VARCHAR(64) NOT NULL,
  `ddl_content` TEXT NOT NULL,
  `status` VARCHAR(20) NOT NULL DEFAULT 'generated',
  `migration_file` VARCHAR(255) NULL,
  `applied_at` DATETIME(3) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.df_import_file ====================
CREATE TABLE IF NOT EXISTS `df_import_file` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `view_def_id` BIGINT NOT NULL,
  `file_name` VARCHAR(255) NOT NULL,
  `file_hash` VARCHAR(64) NOT NULL,
  `uploader_id` BIGINT NULL,
  `batch_id` BIGINT NULL,
  `status` VARCHAR(20) NOT NULL DEFAULT 'parsing',
  `error_msg` VARCHAR(2000) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY (`view_def_id`, `file_hash`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_ba_index ====================
CREATE TABLE IF NOT EXISTS `ods_ba_index` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `relation_field` VARCHAR(255) NULL,
  `uniq_field` TEXT NULL,
  `patient_id` TEXT NULL,
  `visit_id` TEXT NULL,
  `rysj` DATETIME(3) NULL,
  `qd_rysj` DATETIME(3) NULL,
  `cysj` DATETIME(3) NULL,
  `qd_cysj` DATETIME(3) NULL,
  `bmsj` DATETIME(3) NULL,
  `ba_last_modify_time` DATETIME(3) NULL,
  `bah` TEXT NULL,
  `zycs` DECIMAL(20,6) NULL,
  `xm` TEXT NULL,
  `zyh` TEXT NULL,
  `brfb` TEXT NULL,
  `hzzt` TEXT NULL,
  `mr_status` TEXT NULL,
  `ryksmc` TEXT NULL,
  `cyksmc` TEXT NULL,
  `zzys` TEXT NULL,
  `ysxm` TEXT NULL,
  `ksmc` TEXT NULL,
  `jssj` DATETIME(3) NULL,
  `psn_no` TEXT NULL,
  `setl_id` TEXT NULL,
  `setl_time` DATETIME(3) NULL,
  `mdtrt_id` TEXT NULL,
  `insutype` TEXT NULL,
  `med_type` TEXT NULL,
  `insuplc_admdvs` TEXT NULL,
  `bryblx` TEXT NULL,
  `jszt` TEXT NULL,
  `zfy` DECIMAL(16,2) NULL,
  `tczffy` DECIMAL(16,2) NULL,
  `update_time` DATETIME(3) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `RELATION_FIELD`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_ba ====================
CREATE TABLE IF NOT EXISTS `ods_ba` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `update_date` DATETIME(3) NULL,
  `uniq_field` TEXT NULL,
  `relation_field` VARCHAR(255) NULL,
  `patient_id` VARCHAR(255) NULL,
  `visit_id` VARCHAR(255) NULL,
  `ybjg` VARCHAR(255) NULL,
  `ybjgdm` VARCHAR(255) NULL,
  `ddyljgdm` VARCHAR(255) NULL,
  `ddyljgmc` VARCHAR(255) NULL,
  `jgbm` VARCHAR(255) NULL,
  `jgtbr` VARCHAR(255) NULL,
  `ybjgjbr` VARCHAR(255) NULL,
  `ybjgjbrdm` VARCHAR(255) NULL,
  `cbd` VARCHAR(255) NULL,
  `ybzffs` VARCHAR(255) NULL,
  `yblx` VARCHAR(255) NULL,
  `bryblx` VARCHAR(255) NULL,
  `tsrylx` VARCHAR(255) NULL,
  `lsh` VARCHAR(255) NULL,
  `jzlsh` VARCHAR(255) NULL,
  `ywlsh` VARCHAR(255) NULL,
  `ybjsdj` VARCHAR(255) NULL,
  `pjdm` VARCHAR(255) NULL,
  `pjhm` VARCHAR(255) NULL,
  `jsqjqs` DATETIME(3) NULL,
  `jsqjjz` DATETIME(3) NULL,
  `mzzdkb` VARCHAR(50) NULL,
  `mzjzrq` DATETIME(3) NULL,
  `zyyllx` VARCHAR(1) NULL,
  `jssj` DATETIME(3) NULL,
  `ybjslsh` VARCHAR(50) NULL,
  `htdw` VARCHAR(50) NULL,
  `mc_code` VARCHAR(255) NULL,
  `jkkh` VARCHAR(50) NULL,
  `ylfkfs` VARCHAR(50) NULL,
  `bah` VARCHAR(50) NULL,
  `zycs` VARCHAR(20) NULL,
  `xm` VARCHAR(100) NULL,
  `xb` VARCHAR(20) NULL,
  `zjlb` VARCHAR(32) NULL,
  `sfzh` VARCHAR(128) NULL,
  `csrq` VARCHAR(20) NULL,
  `nl` DECIMAL(20,6) NULL,
  `bzyzsnl` DECIMAL(20,6) NULL,
  `xsecstz` DECIMAL(20,6) NULL,
  `xsecstz2` DECIMAL(20,6) NULL,
  `xsecstz3` DECIMAL(20,6) NULL,
  `xsecstz4` DECIMAL(20,6) NULL,
  `xsecstz5` DECIMAL(20,6) NULL,
  `xserylx` VARCHAR(1) NULL,
  `xserytz` DECIMAL(20,6) NULL,
  `gj` VARCHAR(50) NULL,
  `mz` VARCHAR(50) NULL,
  `zy` VARCHAR(50) NULL,
  `hy` VARCHAR(50) NULL,
  `gg_sheng` VARCHAR(50) NULL,
  `gg_shi` VARCHAR(50) NULL,
  `gg` VARCHAR(150) NULL,
  `csd_sheng` VARCHAR(50) NULL,
  `csd_shi` VARCHAR(50) NULL,
  `csd_xian` VARCHAR(50) NULL,
  `csd_jd` VARCHAR(50) NULL,
  `csd` VARCHAR(150) NULL,
  `hkdz_sheng` VARCHAR(50) NULL,
  `hkdz_shi` VARCHAR(50) NULL,
  `hkdz_xian` VARCHAR(50) NULL,
  `hkdz_jd` VARCHAR(50) NULL,
  `hkdz` VARCHAR(150) NULL,
  `yb2` VARCHAR(50) NULL,
  `xzz_sheng` VARCHAR(50) NULL,
  `xzz_shi` VARCHAR(50) NULL,
  `xzz_xian` VARCHAR(50) NULL,
  `xzz_jd` VARCHAR(50) NULL,
  `xzz` TEXT NULL,
  `yb1` VARCHAR(50) NULL,
  `dh` VARCHAR(50) NULL,
  `gzdwjdz` TEXT NULL,
  `gzdw_mc` VARCHAR(50) NULL,
  `dwdh` VARCHAR(50) NULL,
  `yb3` VARCHAR(50) NULL,
  `lxrxm` VARCHAR(50) NULL,
  `gx` VARCHAR(50) NULL,
  `dh2` VARCHAR(50) NULL,
  `dz` TEXT NULL,
  `lxrdz_xian` VARCHAR(50) NULL,
  `lxrdz_shi` VARCHAR(50) NULL,
  `lxrdz_sheng` VARCHAR(50) NULL,
  `brly` VARCHAR(50) NULL,
  `rytj` VARCHAR(50) NULL,
  `zllb` VARCHAR(1) NULL,
  `rysj` VARCHAR(20) NULL,
  `rysjs` DECIMAL(20,6) NULL,
  `rykb` VARCHAR(50) NULL,
  `ryksbm` VARCHAR(50) NULL,
  `rybf` VARCHAR(100) NULL,
  `rybqbm` VARCHAR(50) NULL,
  `rybqmc` VARCHAR(100) NULL,
  `rybfbm` VARCHAR(50) NULL,
  `rybfmc` VARCHAR(100) NULL,
  `zkkb` VARCHAR(50) NULL,
  `cysj` VARCHAR(20) NULL,
  `cysjs` DECIMAL(20,6) NULL,
  `cykb` VARCHAR(50) NULL,
  `cyksbm` VARCHAR(50) NULL,
  `cybf` VARCHAR(100) NULL,
  `cybqbm` VARCHAR(50) NULL,
  `cybqmc` VARCHAR(100) NULL,
  `cybfbm` VARCHAR(50) NULL,
  `cybfmc` VARCHAR(100) NULL,
  `sjzyts` VARCHAR(20) NULL,
  `rysqk` VARCHAR(10) NULL,
  `ry_zdbm` VARCHAR(10) NULL,
  `ry_zdmc` VARCHAR(45) NULL,
  `qzrq` VARCHAR(20) NULL,
  `ywgm` VARCHAR(100) NULL,
  `gmyw` VARCHAR(200) NULL,
  `swhzsj` VARCHAR(50) NULL,
  `xx` VARCHAR(50) NULL,
  `rh` VARCHAR(50) NULL,
  `hbsag` VARCHAR(5) NULL,
  `sf_sx` DECIMAL(20,6) NULL,
  `sxfy` VARCHAR(5) NULL,
  `kzr_bh` VARCHAR(50) NULL,
  `kzr` VARCHAR(100) NULL,
  `kzr_zsbm` VARCHAR(50) NULL,
  `zrys_bh` VARCHAR(50) NULL,
  `zrys` VARCHAR(100) NULL,
  `zrys_zsbm` VARCHAR(50) NULL,
  `zzys_bh` VARCHAR(50) NULL,
  `zzys` VARCHAR(100) NULL,
  `zzys_zsbm` VARCHAR(50) NULL,
  `zyys_bh` VARCHAR(50) NULL,
  `zyys` VARCHAR(100) NULL,
  `zyys_zsbm` VARCHAR(50) NULL,
  `zrhs_bh` VARCHAR(50) NULL,
  `zrhs` VARCHAR(100) NULL,
  `zrhs_zsbm` VARCHAR(50) NULL,
  `jxys_bh` VARCHAR(50) NULL,
  `jxys` VARCHAR(100) NULL,
  `sxys_bh` VARCHAR(50) NULL,
  `sxys` VARCHAR(100) NULL,
  `bmy_bh` VARCHAR(50) NULL,
  `bmy` VARCHAR(100) NULL,
  `zkys_bh` VARCHAR(50) NULL,
  `zkys` VARCHAR(100) NULL,
  `zkhs_bh` VARCHAR(50) NULL,
  `zkhs` VARCHAR(100) NULL,
  `zzys_yb_code` VARCHAR(50) NULL,
  `zzys_xm` VARCHAR(50) NULL,
  `zrhs_yb_code` VARCHAR(50) NULL,
  `bazl` VARCHAR(100) NULL,
  `zkrq` VARCHAR(20) NULL,
  `sfyfjhecss` VARCHAR(16) NULL,
  `zqss` VARCHAR(20) NULL,
  `sfrjss` VARCHAR(32) NULL,
  `lyfs` VARCHAR(100) NULL,
  `yzzy_yljg` TEXT NULL,
  `yzzy_jgdm` VARCHAR(100) NULL,
  `wsy_yljg` TEXT NULL,
  `zsq_jgdm` VARCHAR(100) NULL,
  `sfzzyjh` VARCHAR(100) NULL,
  `md` VARCHAR(100) NULL,
  `ryq_t` DECIMAL(20,6) NULL,
  `ryq_xs` DECIMAL(20,6) NULL,
  `ryq_f` DECIMAL(20,6) NULL,
  `ryh_t` DECIMAL(20,6) NULL,
  `ryh_xs` DECIMAL(20,6) NULL,
  `ryh_f` DECIMAL(20,6) NULL,
  `ycfxj` DECIMAL(20,6) NULL,
  `wcfxj` DECIMAL(20,6) NULL,
  `rcshnlpdlb_cy` VARCHAR(16) NULL,
  `rcshnlpdlb_ry` VARCHAR(16) NULL,
  `sf_sw` DECIMAL(20,6) NULL,
  `sslclj` VARCHAR(100) NULL,
  `lclj_rzqk` VARCHAR(255) NULL,
  `lclj_wcqk` VARCHAR(255) NULL,
  `lcljgl` VARCHAR(100) NULL,
  `zyyj` VARCHAR(100) NULL,
  `zyzlsb` VARCHAR(100) NULL,
  `zyzljs` VARCHAR(100) NULL,
  `bzsh` VARCHAR(100) NULL,
  `sf_sykss` DECIMAL(20,6) NULL,
  `kss_fa` VARCHAR(32) NULL,
  `kss_md` VARCHAR(32) NULL,
  `kss_sfsy` VARCHAR(16) NULL,
  `kss_sfts` VARCHAR(32) NULL,
  `crbbg` VARCHAR(32) NULL,
  `tjhlts` VARCHAR(5) NULL,
  `yjhlts` VARCHAR(5) NULL,
  `ejhlts` VARCHAR(5) NULL,
  `sjhlts` VARCHAR(5) NULL,
  `zrfs` VARCHAR(32) NULL,
  `sqyyzrmc` TEXT NULL,
  `yltzrmc` TEXT NULL,
  `qtzrmc` TEXT NULL,
  `zcfs` VARCHAR(32) NULL,
  `zczsqyymc` TEXT NULL,
  `zczyltmc` TEXT NULL,
  `zyqjsfqj` VARCHAR(255) NULL,
  `qjcs` DECIMAL(20,6) NULL,
  `qjcgcs` DECIMAL(20,6) NULL,
  `zyqjsfcxwz` VARCHAR(16) NULL,
  `sfzzjhs` VARCHAR(16) NULL,
  `zzjhcszj` DECIMAL(20,6) NULL,
  `zdfhqk_lcybl` VARCHAR(16) NULL,
  `zdfhqk_ryycy` VARCHAR(16) NULL,
  `zdfhqk_sqysh` VARCHAR(16) NULL,
  `zkjb` VARCHAR(50) NULL,
  `dq_user` VARCHAR(50) NULL,
  `is_sfbm` VARCHAR(20) NULL,
  `fileid` VARCHAR(100) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `RELATION_FIELD`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_diag ====================
CREATE TABLE IF NOT EXISTS `ods_diag` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `relation_field` VARCHAR(100) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `diag_name` VARCHAR(100) NULL,
  `diag_name2` VARCHAR(100) NULL,
  `diag_code` VARCHAR(100) NULL,
  `diag_code2` VARCHAR(100) NULL,
  `in_condition` VARCHAR(1) NULL,
  `out_situation` VARCHAR(1) NULL,
  `prefixdiag` VARCHAR(100) NULL,
  `postfixdiag` VARCHAR(100) NULL,
  `blh` VARCHAR(100) NULL,
  `blms` VARCHAR(100) NULL,
  `diag_type` VARCHAR(1) NULL,
  `diag_seq` VARCHAR(2) NULL,
  `diag_time` TEXT NULL,
  PRIMARY KEY (`_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_oper ====================
CREATE TABLE IF NOT EXISTS `ods_oper` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `relation_field` VARCHAR(100) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `oper_name` VARCHAR(100) NULL,
  `oper_name2` VARCHAR(100) NULL,
  `oper_code` VARCHAR(100) NULL,
  `oper_code2` VARCHAR(100) NULL,
  `oper_date` VARCHAR(100) NULL,
  `oper_level` DECIMAL(1,0) NULL,
  `oper_doc_name` VARCHAR(100) NULL,
  `first_ass_name` VARCHAR(100) NULL,
  `second_ass_name` VARCHAR(100) NULL,
  `incision_class` VARCHAR(100) NULL,
  `healing` VARCHAR(100) NULL,
  `anesthesia_type` DECIMAL(1,0) NULL,
  `anesthesia_doc_name` VARCHAR(100) NULL,
  `anesthesia_level` DECIMAL(1,0) NULL,
  `oper_duration_hours` DECIMAL(7,2) NULL,
  `oper_doc_mc_code` VARCHAR(100) NULL,
  `oper_doc_prac_code` VARCHAR(100) NULL,
  `anesthesia_doc_mc_code` VARCHAR(100) NULL,
  `anesthesia_doc_prac_code` VARCHAR(100) NULL,
  `data_type` DECIMAL(1,0) NULL,
  `zqss` DECIMAL(1,0) NULL,
  `oper_seq` VARCHAR(1) NULL,
  `oper_dept_code` VARCHAR(100) NULL,
  `oper_dept_name` VARCHAR(100) NULL,
  `oper_start_time` VARCHAR(100) NULL,
  `oper_end_time` VARCHAR(100) NULL,
  `anes_start_time` VARCHAR(100) NULL,
  `anes_end_time` VARCHAR(100) NULL,
  `anes_dept_code` VARCHAR(100) NULL,
  `anes_dept_name` VARCHAR(100) NULL,
  `anes_duration_hours` DECIMAL(7,2) NULL,
  PRIMARY KEY (`_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_fee ====================
CREATE TABLE IF NOT EXISTS `ods_fee` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `relation_field` VARCHAR(100) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `fee_code` VARCHAR(100) NULL,
  `fee_number` DECIMAL(16,2) NULL,
  PRIMARY KEY (`_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_fee_yb ====================
CREATE TABLE IF NOT EXISTS `ods_fee_yb` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `relation_field` VARCHAR(100) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `fee_code` VARCHAR(100) NULL,
  `fee_number` DECIMAL(16,2) NULL,
  PRIMARY KEY (`_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_balb ====================
CREATE TABLE IF NOT EXISTS `ods_balb` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `uniq_field` VARCHAR(128) NULL,
  `relation_field` VARCHAR(128) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `bah` VARCHAR(64) NULL,
  `create_date` DATETIME(3) NULL,
  `update_date` DATETIME(3) NULL,
  `hospital_code` VARCHAR(64) NULL,
  `cwdm` VARCHAR(64) NULL,
  `hzdm` VARCHAR(64) NULL,
  `hzxm` VARCHAR(64) NULL,
  `xb` VARCHAR(16) NULL,
  `csrq` VARCHAR(20) NULL,
  `nl` DECIMAL(20,6) NULL,
  `bzyzsnl` DECIMAL(20,6) NULL,
  `xsecstz` DECIMAL(20,6) NULL,
  `xserytz` DECIMAL(20,6) NULL,
  `ryksdm` VARCHAR(64) NULL,
  `ryksmc` VARCHAR(64) NULL,
  `ksdm` VARCHAR(64) NULL,
  `ksmc` VARCHAR(64) NULL,
  `cyksdm` VARCHAR(64) NULL,
  `cyksmc` VARCHAR(64) NULL,
  `ryysdm` VARCHAR(64) NULL,
  `ryysxm` VARCHAR(64) NULL,
  `ysdm` VARCHAR(64) NULL,
  `ysxm` VARCHAR(64) NULL,
  `ylzmc` VARCHAR(64) NULL,
  `cyysdm` VARCHAR(64) NULL,
  `cyysxm` VARCHAR(64) NULL,
  `ryrq` DATETIME(3) NULL,
  `cyrq` DATETIME(3) NULL,
  `bazflx` VARCHAR(64) NULL,
  `hzzt` TEXT NULL,
  `yb` VARCHAR(64) NULL,
  `bryblx` VARCHAR(64) NULL,
  `cyyb` VARCHAR(64) NULL,
  `jssj` DATETIME(3) NULL,
  `blyb` VARCHAR(64) NULL,
  `zddm` VARCHAR(64) NULL,
  `zdmc` VARCHAR(64) NULL,
  `ryzd` TEXT NULL,
  `cyzd` TEXT NULL,
  `ryysqm` VARCHAR(64) NULL,
  `cyysqm` VARCHAR(64) NULL,
  `ryfs` VARCHAR(64) NULL,
  `zyh` VARCHAR(18) NULL,
  `hospital_id` VARCHAR(50) NULL,
  `tczfje` DECIMAL(20,6) NULL,
  `psn_no` TEXT NULL,
  `setl_id` TEXT NULL,
  `setl_time` DATETIME(3) NULL,
  `mdtrt_id` TEXT NULL,
  `insutype` TEXT NULL,
  `med_type` TEXT NULL,
  `insuplc_admdvs` TEXT NULL,
  `rykb` TEXT NULL,
  `cykb` TEXT NULL,
  `zrhs_bh` TEXT NULL,
  `zrhs` TEXT NULL,
  `rytj` TEXT NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `RELATION_FIELD`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_fee_detail ====================
CREATE TABLE IF NOT EXISTS `ods_fee_detail` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `uniq_field` VARCHAR(128) NULL,
  `relation_field` VARCHAR(128) NULL,
  `patient_id` VARCHAR(128) NULL,
  `visit_id` VARCHAR(128) NULL,
  `bah` VARCHAR(64) NULL,
  `create_date` DATETIME(3) NULL,
  `update_date` DATETIME(3) NULL,
  `yzxh` VARCHAR(64) NULL,
  `xh` VARCHAR(64) NULL,
  `fydm` VARCHAR(64) NULL,
  `bzjs` VARCHAR(1) NULL,
  `fymc` VARCHAR(512) NULL,
  `gg` VARCHAR(64) NULL,
  `dj` DECIMAL(20,6) NULL,
  `sl` DECIMAL(20,6) NULL,
  `dw` VARCHAR(64) NULL,
  `je` DECIMAL(20,6) NULL,
  `kdksmc` VARCHAR(64) NULL,
  `kdksdm` VARCHAR(64) NULL,
  `ksdm` VARCHAR(64) NULL,
  `ksmc` VARCHAR(64) NULL,
  `zxrq` DATETIME(3) NULL,
  `xmdm` VARCHAR(64) NULL,
  `xmmc` VARCHAR(64) NULL,
  `ynxmmc` VARCHAR(64) NULL,
  `tfxh` VARCHAR(64) NULL,
  `ybdm` VARCHAR(64) NULL,
  `hospital_id` VARCHAR(50) NULL,
  PRIMARY KEY (`_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_order ====================
CREATE TABLE IF NOT EXISTS `ods_order` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `update_date` DATETIME(3) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `relation_field` VARCHAR(250) NULL,
  `bah` VARCHAR(50) NULL,
  `y_id` VARCHAR(50) NULL,
  `rysj` DATETIME(3) NULL,
  `cysj` DATETIME(3) NULL,
  `cyks` VARCHAR(50) NULL,
  `kjyzks` VARCHAR(50) NULL,
  `kjyzysxm` VARCHAR(50) NULL,
  `zxks` VARCHAR(50) NULL,
  `yzkjsj` DATETIME(3) NULL,
  `yzlb` TEXT NULL,
  `yznr` VARCHAR(255) NULL,
  `yznrbm` VARCHAR(50) NULL,
  `xmmc` VARCHAR(50) NULL,
  `xmmcbm` VARCHAR(50) NULL,
  `xmlb` VARCHAR(100) NULL,
  `xmlbid` VARCHAR(50) NULL,
  `xmgg` VARCHAR(50) NULL,
  `ywsy_dcjl` DECIMAL(20,6) NULL,
  `jldw` VARCHAR(10) NULL,
  `ywsy_pl` VARCHAR(20) NULL,
  `ywsytj` VARCHAR(50) NULL,
  `sl` DECIMAL(20,6) NULL,
  `xsdw` VARCHAR(10) NULL,
  `bzdj` DECIMAL(20,6) NULL,
  `je` DECIMAL(20,6) NULL,
  `yzzxsj` DATETIME(3) NULL,
  `zxhs` VARCHAR(20) NULL,
  `yztzsj` DATETIME(3) NULL,
  `ynydfl_dl` VARCHAR(20) NULL,
  `ynydfl_zl` VARCHAR(20) NULL,
  `ynydfl_xl` VARCHAR(20) NULL,
  `sfjrlclj` TEXT NULL,
  `sfdsy` TEXT NULL,
  `sfkss` TEXT NULL,
  `sffzyy` TEXT NULL,
  PRIMARY KEY (`_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_icu ====================
CREATE TABLE IF NOT EXISTS `ods_icu` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `relation_field` VARCHAR(100) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `icu_name` VARCHAR(100) NULL,
  `icu_type` VARCHAR(10) NULL,
  `inicucount` DECIMAL(20,6) NULL,
  `in_icu_time` DATETIME(3) NULL,
  `out_icu_time` DATETIME(3) NULL,
  `in_icu_hours` DECIMAL(10,0) NULL,
  `hxj_hours` DECIMAL(7,1) NULL,
  `icu_dept_code` VARCHAR(100) NULL,
  `apachei_score` VARCHAR(10) NULL,
  PRIMARY KEY (`_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_blood_trans ====================
CREATE TABLE IF NOT EXISTS `ods_blood_trans` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `relation_field` VARCHAR(255) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `blood_type` VARCHAR(255) NULL,
  `blood_quantity` DECIMAL(20,6) NULL,
  `blood_unit` VARCHAR(255) NULL,
  PRIMARY KEY (`_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_mr_doc ====================
CREATE TABLE IF NOT EXISTS `ods_mr_doc` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `update_date` DATETIME(3) NULL,
  `uniq_field` VARCHAR(128) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `relation_field` VARCHAR(128) NULL,
  `bah` VARCHAR(64) NULL,
  `bamc` VARCHAR(128) NULL,
  `wbmc` VARCHAR(128) NULL,
  `wbnr` TEXT NULL,
  `create_date` DATETIME(3) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `UNIQ_FIELD`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_exam_report ====================
CREATE TABLE IF NOT EXISTS `ods_exam_report` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `uniq_field` VARCHAR(128) NULL,
  `relation_field` VARCHAR(128) NULL,
  `bah` VARCHAR(64) NULL,
  `create_date` DATETIME(3) NULL,
  `update_date` DATETIME(3) NULL,
  `check_report_date` DATETIME(3) NULL,
  `check_position` TEXT NULL,
  `check_project` VARCHAR(100) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `UNIQ_FIELD`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_lab_report ====================
CREATE TABLE IF NOT EXISTS `ods_lab_report` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `uniq_field` VARCHAR(128) NULL,
  `relation_field` VARCHAR(128) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `bah` VARCHAR(64) NULL,
  `create_date` DATETIME(3) NULL,
  `update_date` DATETIME(3) NULL,
  `electronic_note_no` VARCHAR(20) NULL,
  `project_no` VARCHAR(3) NULL,
  `project_name` TEXT NULL,
  `examine_applicant_org_name` VARCHAR(70) NULL,
  `examine_applicant_dept_name` VARCHAR(50) NULL,
  `specimen_type` VARCHAR(20) NULL,
  `examine_sample_no` VARCHAR(20) NULL,
  `specimen_status` VARCHAR(20) NULL,
  `sample_sampling_date` DATETIME(3) NULL,
  `receive_sample_date` DATETIME(3) NULL,
  `lab_test_id` VARCHAR(20) NULL,
  `examine_report_org_name` VARCHAR(70) NULL,
  `examine_report_dept_name` VARCHAR(50) NULL,
  `examine_report_res` VARCHAR(200) NULL,
  `examine_result_code` VARCHAR(1) NULL,
  `examine_report_remark` VARCHAR(100) NULL,
  `produce_lab_time` DATETIME(3) NULL,
  `report_doctor_no` VARCHAR(30) NULL,
  `report_doctor_name` VARCHAR(50) NULL,
  `audit_doctor_name` VARCHAR(50) NULL,
  `examine_method` VARCHAR(100) NULL,
  `examine_type` VARCHAR(100) NULL,
  `normal_reference_initerval` VARCHAR(20) NULL,
  `examine_quantify_result` DECIMAL(18,4) NULL,
  `examine_quantify_unit` VARCHAR(20) NULL,
  `checker_name` VARCHAR(50) NULL,
  `examine_doctor_code` VARCHAR(30) NULL,
  `examine_doctor_name` VARCHAR(50) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `UNIQ_FIELD`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_pathology_report ====================
CREATE TABLE IF NOT EXISTS `ods_pathology_report` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `uniq_field` VARCHAR(128) NULL,
  `relation_field` VARCHAR(128) NULL,
  `patient_id` VARCHAR(100) NULL,
  `visit_id` VARCHAR(100) NULL,
  `bah` VARCHAR(64) NULL,
  `create_date` DATETIME(3) NULL,
  `update_date` DATETIME(3) NULL,
  `pathological_number` VARCHAR(18) NULL,
  `frozen_no` VARCHAR(50) NULL,
  `submitted_check_date` DATETIME(3) NULL,
  `report_date` DATETIME(3) NULL,
  `submitted_check_materials` VARCHAR(200) NULL,
  `clinical_diagnose` TEXT NULL,
  `check_res` TEXT NULL,
  `immuno_histochemical` TEXT NULL,
  `pathological_odf` TEXT NULL,
  `report_doctor` VARCHAR(50) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `UNIQ_FIELD`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_dict_physician ====================
CREATE TABLE IF NOT EXISTS `ods_dict_physician` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `ysmc` VARCHAR(255) NULL,
  `ysdm` VARCHAR(255) NULL,
  `ys_ksmc` VARCHAR(255) NULL,
  `ys_ksdm` VARCHAR(255) NULL,
  `ysrole` VARCHAR(255) NULL,
  `yscode` VARCHAR(255) NULL,
  `zc` VARCHAR(50) NULL,
  `zcfl` VARCHAR(20) NULL,
  `zyzs` VARCHAR(50) NULL,
  `zylb` VARCHAR(20) NULL,
  `zyfw` VARCHAR(100) NULL,
  `zyzsyxq` DATETIME(3) NULL,
  `zzzt` VARCHAR(10) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `YSDM`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_dict_dept ====================
CREATE TABLE IF NOT EXISTS `ods_dict_dept` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `ksdm` VARCHAR(255) NULL,
  `kscode_v` VARCHAR(255) NULL,
  `kscode_b` VARCHAR(255) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `KSDM`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_infection ====================
CREATE TABLE IF NOT EXISTS `ods_infection` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `relation_field` VARCHAR(100) NULL,
  `uniq_field` VARCHAR(100) NULL,
  `update_date` DATETIME(3) NULL,
  `ygbh` VARCHAR(50) NULL,
  `ygbz` DECIMAL(1,0) NULL,
  `ygrq` DATETIME(3) NULL,
  `bgrq` DATETIME(3) NULL,
  `gbbm` VARCHAR(50) NULL,
  `gbmc` VARCHAR(100) NULL,
  `bwyxbj` DECIMAL(1,0) NULL,
  `bytmc` VARCHAR(200) NULL,
  `qrxjbj` DECIMAL(1,0) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `YGBH`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_schedule ====================
CREATE TABLE IF NOT EXISTS `ods_schedule` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `uniq_field` VARCHAR(100) NULL,
  `update_date` DATETIME(3) NULL,
  `ksdm` VARCHAR(50) NULL,
  `ksmc` VARCHAR(100) NULL,
  `ysdm` VARCHAR(50) NULL,
  `ysmc` VARCHAR(100) NULL,
  `bcrq` VARCHAR(10) NULL,
  `bcdm` VARCHAR(10) NULL,
  `bcmc` VARCHAR(50) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `UNIQ_FIELD`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_oper_ext ====================
CREATE TABLE IF NOT EXISTS `ods_oper_ext` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `relation_field` VARCHAR(100) NULL,
  `uniq_field` VARCHAR(100) NULL,
  `update_date` DATETIME(3) NULL,
  `oper_seq` VARCHAR(1) NULL,
  `ssqzd` VARCHAR(200) NULL,
  `sshzd` VARCHAR(200) NULL,
  `asa` VARCHAR(10) NULL,
  `cxl` DECIMAL(7,2) NULL,
  `sxl` DECIMAL(7,2) NULL,
  `yfbj` DECIMAL(1,0) NULL,
  `yfyp` VARCHAR(200) NULL,
  `yfsj` DATETIME(3) NULL,
  PRIMARY KEY (`_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_drug_ddd ====================
CREATE TABLE IF NOT EXISTS `ods_drug_ddd` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `ypbm` VARCHAR(50) NULL,
  `ypmc` VARCHAR(200) NULL,
  `update_date` DATETIME(3) NULL,
  `jx` VARCHAR(50) NULL,
  `gg` VARCHAR(100) NULL,
  `jntf` VARCHAR(50) NULL,
  `sfkss` DECIMAL(1,0) NULL,
  `ddd` DECIMAL(18,4) NULL,
  `ddddw` VARCHAR(20) NULL,
  `atc` VARCHAR(50) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `YPBM`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_dip_case ====================
CREATE TABLE IF NOT EXISTS `ods_dip_case` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `xm` VARCHAR(30) NULL,
  `bah` VARCHAR(30) NULL,
  `jzh` VARCHAR(30) NULL,
  `xb` VARCHAR(30) NULL,
  `nl` VARCHAR(30) NULL,
  `yblx` VARCHAR(30) NULL,
  `rysj` DATETIME(3) NULL,
  `ryksbm` VARCHAR(30) NULL,
  `ryks` VARCHAR(30) NULL,
  `cysj` DATETIME(3) NULL,
  `cyksbm` VARCHAR(30) NULL,
  `cyks` VARCHAR(30) NULL,
  `zzysid` VARCHAR(30) NULL,
  `zzys` VARCHAR(30) NULL,
  `lyfs` VARCHAR(30) NULL,
  `zyts` VARCHAR(30) NULL,
  `jssj` DATETIME(3) NULL,
  `zyzdbmjms` VARCHAR(500) NULL,
  `qtzdbmjms` VARCHAR(500) NULL,
  `ssczbmjms` VARCHAR(500) NULL,
  `fflb` VARCHAR(30) NULL,
  `dipdm` VARCHAR(200) NULL,
  `dipmc` VARCHAR(500) NULL,
  `dipfl` VARCHAR(200) NULL,
  `jy` DECIMAL(18,2) NULL,
  `zfje` DECIMAL(18,2) NULL,
  `bzds_fz` DECIMAL(18,2) NULL,
  `blds_fz` DECIMAL(18,2) NULL,
  `dz` DECIMAL(18,2) NULL,
  `fybl` DECIMAL(18,2) NULL,
  `gdblbs` VARCHAR(30) NULL,
  `zfy` DECIMAL(18,2) NULL,
  `yydf` DECIMAL(18,2) NULL,
  `grfd` DECIMAL(18,2) NULL,
  `grfdbl` DECIMAL(18,2) NULL,
  `zffy` DECIMAL(18,2) NULL,
  `zfl` DECIMAL(18,2) NULL,
  `ypfy` DECIMAL(18,2) NULL,
  `yzb` DECIMAL(18,2) NULL,
  `hcfy` DECIMAL(18,2) NULL,
  `hzb` DECIMAL(18,2) NULL,
  `zystys` VARCHAR(30) NULL,
  `sw` VARCHAR(30) NULL,
  `fl` VARCHAR(30) NULL,
  `hl` VARCHAR(30) NULL,
  `dyfhjf` VARCHAR(30) NULL,
  `zd` VARCHAR(30) NULL,
  `zd_3` VARCHAR(30) NULL,
  `nltz` VARCHAR(30) NULL,
  `ccijb` VARCHAR(30) NULL,
  `drgdm` VARCHAR(30) NULL,
  `drgmc` VARCHAR(200) NULL,
  `drgqz` DECIMAL(18,4) NULL,
  `drgfl` DECIMAL(18,4) NULL,
  `drgzfje` DECIMAL(18,2) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `bah`, `jzh`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== datafront.ods_dip_dept_index ====================
CREATE TABLE IF NOT EXISTS `ods_dip_dept_index` (
  `_id` BIGINT NOT NULL AUTO_INCREMENT,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  `source_system` VARCHAR(64) NULL,
  `sync_batch_id` BIGINT NULL,
  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_revoked` SMALLINT NOT NULL DEFAULT 0,
  `stat_time` DATETIME(3) NULL,
  `ksbm` VARCHAR(255) NULL,
  `ks` TEXT NULL,
  `jsbls` DECIMAL(18,2) NULL,
  `jybls` DECIMAL(18,2) NULL,
  `ksbls` DECIMAL(18,2) NULL,
  `gblbls` DECIMAL(18,2) NULL,
  `dblbls` DECIMAL(18,2) NULL,
  `blzfz` DECIMAL(18,2) NULL,
  `pjzyr` DECIMAL(18,2) NULL,
  `cjfy` DECIMAL(18,2) NULL,
  `jy` DECIMAL(18,2) NULL,
  `zfy` DECIMAL(18,2) NULL,
  `cmi` DECIMAL(18,2) NULL,
  `sjxhzs` DECIMAL(18,2) NULL,
  `fyxhzs` DECIMAL(18,2) NULL,
  `zds` DECIMAL(18,2) NULL,
  `zfje` DECIMAL(18,2) NULL,
  `yydf` DECIMAL(18,2) NULL,
  `mfzdf` DECIMAL(18,2) NULL,
  `tcjjzf` DECIMAL(18,2) NULL,
  `grfd` DECIMAL(18,2) NULL,
  `grfdbl` DECIMAL(18,2) NULL,
  `zffy` DECIMAL(18,2) NULL,
  `zfl` DECIMAL(18,2) NULL,
  PRIMARY KEY (`_id`),
  UNIQUE KEY (`org_id`, `ksbm`, `stat_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='df_view_def' AND index_name='idx_df_view_def_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_df_view_def_status` ON `datafront`.`df_view_def` (`status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='df_field_map' AND index_name='idx_df_field_map_view') > 0, 'SELECT 1', 'CREATE INDEX `idx_df_field_map_view` ON `datafront`.`df_field_map` (`view_def_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='df_sync_task' AND index_name='idx_df_sync_task_enabled') > 0, 'SELECT 1', 'CREATE INDEX `idx_df_sync_task_enabled` ON `datafront`.`df_sync_task` (`enabled`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='df_consume_task' AND index_name='idx_df_consume_task_svc') > 0, 'SELECT 1', 'CREATE INDEX `idx_df_consume_task_svc` ON `datafront`.`df_consume_task` (`consumer_service`, `enabled`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='df_batch' AND index_name='idx_df_batch_task') > 0, 'SELECT 1', 'CREATE INDEX `idx_df_batch_task` ON `datafront`.`df_batch` (`task_type`, `task_id`, `started_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='df_batch' AND index_name='idx_df_batch_time') > 0, 'SELECT 1', 'CREATE INDEX `idx_df_batch_time` ON `datafront`.`df_batch` (`started_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_ba_index' AND index_name='idx_ods_ba_index_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_ba_index_key` ON `datafront`.`ods_ba_index` (`org_id`, `relation_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_ba_index' AND index_name='idx_ods_ba_index_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_ba_index_batch` ON `datafront`.`ods_ba_index` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_ba' AND index_name='idx_ods_ba_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_ba_key` ON `datafront`.`ods_ba` (`org_id`, `relation_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_ba' AND index_name='idx_ods_ba_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_ba_batch` ON `datafront`.`ods_ba` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_diag' AND index_name='idx_ods_diag_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_diag_key` ON `datafront`.`ods_diag` (`org_id`, `relation_field`, `diag_seq`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_diag' AND index_name='idx_ods_diag_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_diag_batch` ON `datafront`.`ods_diag` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_oper' AND index_name='idx_ods_oper_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_oper_key` ON `datafront`.`ods_oper` (`org_id`, `relation_field`, `oper_seq`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_oper' AND index_name='idx_ods_oper_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_oper_batch` ON `datafront`.`ods_oper` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_fee' AND index_name='idx_ods_fee_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_fee_key` ON `datafront`.`ods_fee` (`org_id`, `relation_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_fee' AND index_name='idx_ods_fee_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_fee_batch` ON `datafront`.`ods_fee` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_fee_yb' AND index_name='idx_ods_fee_yb_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_fee_yb_key` ON `datafront`.`ods_fee_yb` (`org_id`, `relation_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_fee_yb' AND index_name='idx_ods_fee_yb_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_fee_yb_batch` ON `datafront`.`ods_fee_yb` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_balb' AND index_name='idx_ods_balb_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_balb_key` ON `datafront`.`ods_balb` (`org_id`, `relation_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_balb' AND index_name='idx_ods_balb_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_balb_batch` ON `datafront`.`ods_balb` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_fee_detail' AND index_name='idx_ods_fee_detail_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_fee_detail_key` ON `datafront`.`ods_fee_detail` (`org_id`, `relation_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_fee_detail' AND index_name='idx_ods_fee_detail_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_fee_detail_batch` ON `datafront`.`ods_fee_detail` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_order' AND index_name='idx_ods_order_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_order_key` ON `datafront`.`ods_order` (`org_id`, `relation_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_order' AND index_name='idx_ods_order_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_order_batch` ON `datafront`.`ods_order` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_icu' AND index_name='idx_ods_icu_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_icu_key` ON `datafront`.`ods_icu` (`org_id`, `relation_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_icu' AND index_name='idx_ods_icu_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_icu_batch` ON `datafront`.`ods_icu` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_blood_trans' AND index_name='idx_ods_blood_trans_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_blood_trans_key` ON `datafront`.`ods_blood_trans` (`org_id`, `relation_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_blood_trans' AND index_name='idx_ods_blood_trans_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_blood_trans_batch` ON `datafront`.`ods_blood_trans` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_mr_doc' AND index_name='idx_ods_mr_doc_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_mr_doc_key` ON `datafront`.`ods_mr_doc` (`org_id`, `uniq_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_mr_doc' AND index_name='idx_ods_mr_doc_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_mr_doc_batch` ON `datafront`.`ods_mr_doc` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_exam_report' AND index_name='idx_ods_exam_report_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_exam_report_key` ON `datafront`.`ods_exam_report` (`org_id`, `uniq_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_exam_report' AND index_name='idx_ods_exam_report_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_exam_report_batch` ON `datafront`.`ods_exam_report` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_lab_report' AND index_name='idx_ods_lab_report_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_lab_report_key` ON `datafront`.`ods_lab_report` (`org_id`, `uniq_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_lab_report' AND index_name='idx_ods_lab_report_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_lab_report_batch` ON `datafront`.`ods_lab_report` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_pathology_report' AND index_name='idx_ods_pathology_report_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_pathology_report_key` ON `datafront`.`ods_pathology_report` (`org_id`, `uniq_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_pathology_report' AND index_name='idx_ods_pathology_report_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_pathology_report_batch` ON `datafront`.`ods_pathology_report` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_dict_physician' AND index_name='idx_ods_dict_physician_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_dict_physician_key` ON `datafront`.`ods_dict_physician` (`org_id`, `ysdm`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_dict_physician' AND index_name='idx_ods_dict_physician_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_dict_physician_batch` ON `datafront`.`ods_dict_physician` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_dict_dept' AND index_name='idx_ods_dict_dept_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_dict_dept_key` ON `datafront`.`ods_dict_dept` (`org_id`, `ksdm`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_dict_dept' AND index_name='idx_ods_dict_dept_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_dict_dept_batch` ON `datafront`.`ods_dict_dept` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_infection' AND index_name='idx_ods_infection_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_infection_key` ON `datafront`.`ods_infection` (`org_id`, `ygbh`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_infection' AND index_name='idx_ods_infection_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_infection_batch` ON `datafront`.`ods_infection` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_schedule' AND index_name='idx_ods_schedule_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_schedule_key` ON `datafront`.`ods_schedule` (`org_id`, `uniq_field`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_schedule' AND index_name='idx_ods_schedule_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_schedule_batch` ON `datafront`.`ods_schedule` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_oper_ext' AND index_name='idx_ods_oper_ext_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_oper_ext_key` ON `datafront`.`ods_oper_ext` (`org_id`, `relation_field`, `oper_seq`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_oper_ext' AND index_name='idx_ods_oper_ext_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_oper_ext_batch` ON `datafront`.`ods_oper_ext` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_drug_ddd' AND index_name='idx_ods_drug_ddd_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_drug_ddd_key` ON `datafront`.`ods_drug_ddd` (`org_id`, `ypbm`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_drug_ddd' AND index_name='idx_ods_drug_ddd_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_drug_ddd_batch` ON `datafront`.`ods_drug_ddd` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_dip_case' AND index_name='idx_ods_dip_case_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_dip_case_key` ON `datafront`.`ods_dip_case` (`org_id`, `bah`, `jzh`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_dip_case' AND index_name='idx_ods_dip_case_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_dip_case_batch` ON `datafront`.`ods_dip_case` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_dip_dept_index' AND index_name='idx_ods_dip_dept_index_key') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_dip_dept_index_key` ON `datafront`.`ods_dip_dept_index` (`org_id`, `ksbm`, `stat_time`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ods_dip_dept_index' AND index_name='idx_ods_dip_dept_index_batch') > 0, 'SELECT 1', 'CREATE INDEX `idx_ods_dip_dept_index_batch` ON `datafront`.`ods_dip_dept_index` (`sync_batch_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND table_name='df_view_def' AND constraint_name='df_view_def_source_conn_id_fkey') > 0, 'SELECT 1', 'ALTER TABLE `datafront`.`df_view_def` ADD CONSTRAINT `df_view_def_source_conn_id_fkey` FOREIGN KEY (`source_conn_id`) REFERENCES `datafront`.`df_connection` (`id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND table_name='df_field_map' AND constraint_name='df_field_map_view_def_id_fkey') > 0, 'SELECT 1', 'ALTER TABLE `datafront`.`df_field_map` ADD CONSTRAINT `df_field_map_view_def_id_fkey` FOREIGN KEY (`view_def_id`) REFERENCES `datafront`.`df_view_def` (`id`) ON DELETE CASCADE');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND table_name='df_sync_task' AND constraint_name='df_sync_task_view_def_id_fkey') > 0, 'SELECT 1', 'ALTER TABLE `datafront`.`df_sync_task` ADD CONSTRAINT `df_sync_task_view_def_id_fkey` FOREIGN KEY (`view_def_id`) REFERENCES `datafront`.`df_view_def` (`id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND table_name='df_watermark' AND constraint_name='df_watermark_view_def_id_fkey') > 0, 'SELECT 1', 'ALTER TABLE `datafront`.`df_watermark` ADD CONSTRAINT `df_watermark_view_def_id_fkey` FOREIGN KEY (`view_def_id`) REFERENCES `datafront`.`df_view_def` (`id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND table_name='df_check_result' AND constraint_name='df_check_result_batch_id_fkey') > 0, 'SELECT 1', 'ALTER TABLE `datafront`.`df_check_result` ADD CONSTRAINT `df_check_result_batch_id_fkey` FOREIGN KEY (`batch_id`) REFERENCES `datafront`.`df_batch` (`id`) ON DELETE CASCADE');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND table_name='df_ddl_history' AND constraint_name='df_ddl_history_view_def_id_fkey') > 0, 'SELECT 1', 'ALTER TABLE `datafront`.`df_ddl_history` ADD CONSTRAINT `df_ddl_history_view_def_id_fkey` FOREIGN KEY (`view_def_id`) REFERENCES `datafront`.`df_view_def` (`id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND table_name='df_import_file' AND constraint_name='df_import_file_view_def_id_fkey') > 0, 'SELECT 1', 'ALTER TABLE `datafront`.`df_import_file` ADD CONSTRAINT `df_import_file_view_def_id_fkey` FOREIGN KEY (`view_def_id`) REFERENCES `datafront`.`df_view_def` (`id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

INSERT IGNORE INTO datafront.df_view_def (view_code, view_name, category, sync_mode, uniq_field, relation_field, watermark_field, target_table, doc_ref, source_object) VALUES
('CMS_V_BA_INDEX', '病案索引视图', '病案', 'incremental', 'RELATION_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_ba_index', 'CMS_V_BA_INDEX', 'CMS_V_BA_INDEX'),
('CMS_V_BA_CHS', '基本信息视图（编目后）', '病案', 'incremental', 'RELATION_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_ba', '基本信息视图CMS_V_BA_CHS', 'CMS_V_BA_CHS'),
('CMS_V_DIAG_CHS', '诊断视图（编目后）', '病案', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_diag', '诊断视图CMS_V_DIAG_CHS', 'CMS_V_DIAG_CHS'),
('CMS_V_OPER_CHS', '手术视图（编目后）', '病案', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_oper', '手术视图CMS_V_OPER_CHS', 'CMS_V_OPER_CHS'),
('CMS_V_FEE', '首页费用视图', '费用', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_fee', '首页费用视图CMS_V_FEE', 'CMS_V_FEE'),
('CMS_V_FEE_YB', '清单费用视图', '费用', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_fee_yb', '清单费用视图CMS_V_FEE_YB', 'CMS_V_FEE_YB'),
('CMS_V_BALB', '病案列表视图', '病案', 'incremental', 'RELATION_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_balb', '病案列表视图CMS_V_BALB', 'CMS_V_BALB'),
('CMS_V_FY', '住院费用明细视图', '费用', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_fee_detail', '住院费用视图CMS_V_FY', 'CMS_V_FY'),
('CMS_V_YZ', '医嘱视图', '医嘱', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_order', '医嘱视图CMS_V_YZ', 'CMS_V_YZ'),
('CMS_V_ICU', '重症监护视图', '重症', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_icu', '重症监护视图CMS_V_ICU', 'CMS_V_ICU'),
('CMS_V_BLOODTRANS', '输血视图', '输血', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_blood_trans', '输血视图CMS_V_BLOODTRANS', 'CMS_V_BLOODTRANS'),
('CMS_V_QBA', '全病案视图（文书）', '文书', 'incremental', 'UNIQ_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_mr_doc', '全病案视图CMS_V_QBA', 'CMS_V_QBA'),
('CMS_V_JCBG', '检查报告视图', '检查', 'incremental', 'UNIQ_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_exam_report', '检查报告视图CMS_V_JCBG', 'CMS_V_JCBG'),
('CMS_V_JYBG', '检验报告视图', '检验', 'incremental', 'UNIQ_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_lab_report', '检验报告视图CMS_V_JYBG', 'CMS_V_JYBG'),
('CMS_V_BLJCBG', '病理检查报告视图', '病理', 'incremental', 'UNIQ_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_pathology_report', '病理检查报告视图CMS_V_BLJCBG', 'CMS_V_BLJCBG'),
('DICT_USER', '医师字典视图', '字典', 'full', 'YSDM', NULL, NULL, 'ods_dict_physician', 'DICT_USER', 'DICT_USER'),
('DICT_DEPT', '科室字典视图', '字典', 'full', 'KSDM', NULL, NULL, 'ods_dict_dept', 'DICT_DEPT', 'DICT_DEPT'),
('CMS_V_YG', '院感事件视图', '院感', 'incremental', 'YGBH', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_infection', '院感事件视图CMS_V_YG', 'CMS_V_YG'),
('CMS_V_SCHEDULE', '排班视图', '排班', 'incremental', 'UNIQ_FIELD', NULL, 'UPDATE_DATE', 'ods_schedule', '排班视图CMS_V_SCHEDULE', 'CMS_V_SCHEDULE'),
('CMS_V_OPER_HG', '手术扩展视图', '手术', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_oper_ext', '手术扩展视图CMS_V_OPER_HG', 'CMS_V_OPER_HG'),
('CMS_V_DRUG_DDD', '药品字典视图（DDD）', '字典', 'full', 'YPBM', NULL, NULL, 'ods_drug_ddd', '药品字典视图CMS_V_DRUG_DDD', 'CMS_V_DRUG_DDD'),
('CMS_V_BRXX', '绩效回传-病例级', '绩效', 'file_import', 'bah', 'bah', NULL, 'ods_dip_case', '绩效回传-CMS_V_BRXX', 'CMS_V_BRXX'),
('CMS_V_KSZS', '绩效回传-科室月度', '绩效', 'file_import', 'stat_time', 'ksbm', NULL, 'ods_dip_dept_index', '绩效回传-CMS_V_KSZS', 'CMS_V_KSZS');

INSERT IGNORE INTO datafront.df_sync_task (task_code, view_def_id, cron_expr, enabled, priority)
SELECT 'sync_' || lower(v.view_code), v.id,
  CASE WHEN v.category IN ('字典') THEN '0 1 * * *'
       WHEN v.sync_mode = 'group_refresh' THEN '10 2 * * *'
       WHEN v.category IN ('检查','检验','病理','文书') THEN '50 2 * * *'
       ELSE '0 2 * * *' END,
  0,
  CASE WHEN v.view_code IN ('CMS_V_BA_INDEX','CMS_V_BA_CHS') THEN 1 ELSE 5 END
FROM datafront.df_view_def v;

INSERT IGNORE INTO datafront.df_consume_task (task_code, consumer_service, task_name, cron_expr, enabled, depends_on_task_code) VALUES
('drg_case_batch', 'bern-drg', '病案主数据跑批（ods_ba→drg.t_drg_mr 及子表）', '0 3 * * *', 1, 'sync_cms_v_ba_chs'),
('drg_dict_batch', 'bern-drg', '字典同步跑批（ods_dict_dept/ods_dip_*→drg）', '30 3 * * *', 1, NULL),
('quota_metric_batch', 'quota', '质控指标计算跑批（ods_ba 等→quota.t_quota_metric_data）', '0 4 * * *', 1, 'sync_cms_v_ba_chs'),
('quota_qc_batch', 'quota', '病案质控跑批（ods_mr_doc→quota 质控记录）', '30 4 * * *', 1, NULL),
('admin_dict_batch', 'administration', '医师资质同步（ods_dict_physician→admin.t_admin_physician）', '0 5 * * *', 1, NULL),
('admin_med_batch', 'administration', '合理用药/手术扩展数据准备（ods_order/ods_oper_ext→admin）', '30 5 * * *', 1, NULL);
