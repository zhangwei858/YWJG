-- 归属：drg 域 owner = bern-drg（docs/数据库Schema所有权与变更约定.md 2.1/2.3）。
-- 背景：这 9 张 CN-DRG 明细表的 DDL 曾因历史原因收编在 quota 的 V3（已应用、校验和不可变，文件原样保留）。
--       自本文件起结构变更权回归 bern-drg：后续 ALTER/INDEX 只允许出现在本服务 migration 目录。
--       两版 DDL 逐字相同、均为 IF NOT EXISTS，任一服务先启动最终结构一致（幂等冗余分发，同共享例程模式）。
--       数据导入：tools/seed_drg_catalogs.py（独立运维脚本，原 quota 启动种子 seed_catalogs 迁出）。

USE `drg`;
SET time_zone = '+08:00';

CREATE TABLE IF NOT EXISTS `t_drg_cn_mdc` (
  id              BIGINT NOT NULL AUTO_INCREMENT,
  mdc_code        VARCHAR(8) NOT NULL,
  mdc_letter      VARCHAR(2),
  mdc_name        VARCHAR(128) NOT NULL,
  adrg_count      INTEGER,
  drg_count       INTEGER,
  surgical_group  INTEGER,
  non_surgical_group INTEGER,
  medical_group   INTEGER,
  mcc_count       INTEGER,
  cc_count        INTEGER,
  no_cc_mcc_count INTEGER,
  no_subdivide_count INTEGER,
  min_weight      DECIMAL(20,6),
  max_weight      DECIMAL(20,6),
  avg_weight      DECIMAL(20,6),
  low_risk_count  INTEGER,
  manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
  created_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  is_deleted      SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uk_mdc_code (mdc_code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS `t_drg_cn_adrg` (
  id              BIGINT NOT NULL AUTO_INCREMENT,
  adrg_code       VARCHAR(8) NOT NULL,
  adrg_name       VARCHAR(256),
  mdc_code        VARCHAR(8) NOT NULL,
  mdc_name        VARCHAR(128) NOT NULL,
  adrg_type       VARCHAR(16),
  cc_mcc_rule     VARCHAR(32),
  drg_count       INTEGER,
  contained_drg_codes TEXT,
  min_weight      DECIMAL(20,6),
  max_weight      DECIMAL(20,6),
  low_risk_count  INTEGER,
  manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
  created_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  is_deleted      SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uk_adrg_code (adrg_code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS `t_drg_cn_drg` (
  id              BIGINT NOT NULL AUTO_INCREMENT,
  seq             INTEGER,
  drg_code        VARCHAR(8) NOT NULL,
  drg_name        VARCHAR(512) NOT NULL,
  mdc_code        VARCHAR(8) NOT NULL,
  mdc_name        VARCHAR(128) NOT NULL,
  adrg_code       VARCHAR(8) NOT NULL,
  adrg_name       VARCHAR(256),
  adrg_type       VARCHAR(16),
  suffix_code     VARCHAR(4),
  cc_mcc_type     VARCHAR(32),
  weight_rw       DECIMAL(20,6),
  is_low_risk     SMALLINT,
  manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
  created_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  is_deleted      SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uk_drg_code (drg_code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS `t_drg_cn_drg_weight` (
  id              BIGINT NOT NULL AUTO_INCREMENT,
  seq             INTEGER,
  drg_code        VARCHAR(8) NOT NULL,
  drg_name        VARCHAR(512) NOT NULL,
  mdc_code        VARCHAR(8) NOT NULL,
  adrg_code       VARCHAR(8) NOT NULL,
  adrg_type       VARCHAR(16),
  cc_mcc_type     VARCHAR(32),
  weight_rw       DECIMAL(20,6),
  percentile_rank VARCHAR(32),
  manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
  created_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  is_deleted      SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uk_drg_weight_drg_code (drg_code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS `t_drg_cn_cc` (
  id              BIGINT NOT NULL AUTO_INCREMENT,
  seq             INTEGER,
  dx_code         VARCHAR(32) NOT NULL,
  dx_name         VARCHAR(256) NOT NULL,
  exclusion_table INTEGER,
  manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
  created_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  is_deleted      SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uk_cc_dx_code (dx_code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS `t_drg_cn_mcc` (
  id              BIGINT NOT NULL AUTO_INCREMENT,
  seq             INTEGER,
  dx_code         VARCHAR(32) NOT NULL,
  dx_name         VARCHAR(256) NOT NULL,
  exclusion_table INTEGER,
  manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
  created_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  is_deleted      SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uk_mcc_dx_code (dx_code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS `t_drg_cn_adrg_dx_detail` (
  id              BIGINT NOT NULL AUTO_INCREMENT,
  mdc_code        VARCHAR(8) NOT NULL,
  adrg_code       VARCHAR(8) NOT NULL,
  adrg_name       VARCHAR(256),
  path            VARCHAR(16),
  condition_type  VARCHAR(32),
  condition_desc  VARCHAR(256),
  source_table    VARCHAR(32),
  seq             INTEGER,
  dx_code         VARCHAR(32) NOT NULL,
  dx_name         VARCHAR(256) NOT NULL,
  manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
  created_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  is_deleted      SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uk_adrg_dx (adrg_code, dx_code, manual_version)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS `t_drg_cn_adrg_surg_detail` (
  id              BIGINT NOT NULL AUTO_INCREMENT,
  mdc_code        VARCHAR(8) NOT NULL,
  adrg_code       VARCHAR(8) NOT NULL,
  adrg_name       VARCHAR(256),
  path            VARCHAR(16),
  condition_type  VARCHAR(32),
  condition_desc  VARCHAR(256),
  source_table    VARCHAR(32),
  seq             INTEGER,
  surg_code       VARCHAR(32) NOT NULL,
  surg_name       VARCHAR(256) NOT NULL,
  is_operating_room SMALLINT,
  manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
  created_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  is_deleted      SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uk_adrg_surg (adrg_code, surg_code, manual_version)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS `t_drg_cn_mdc_dx_detail` (
  id              BIGINT NOT NULL AUTO_INCREMENT,
  mdc_code        VARCHAR(8) NOT NULL,
  mdc_name        VARCHAR(128) NOT NULL,
  trauma_zone     VARCHAR(64),
  seq             INTEGER,
  dx_code         VARCHAR(32) NOT NULL,
  dx_name         VARCHAR(256) NOT NULL,
  manual_version  VARCHAR(16) NOT NULL DEFAULT '2024',
  created_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  is_deleted      SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uk_mdc_dx (mdc_code, dx_code, manual_version)
) ENGINE=InnoDB;
