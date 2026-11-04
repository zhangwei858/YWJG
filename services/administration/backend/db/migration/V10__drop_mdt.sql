-- administration 下线 MDT 会诊功能（2026-11-01）
-- 目的：业务决定整体移除 MDT 功能，删除 2 张业务表与配套编号函数/序列。
-- 契约：迁移会话无默认库，先 USE `admin`；跨域对象显式写 `public`；
--       全部 IF EXISTS，可重放；不触碰会诊管理（t_admin_consult）。
USE `admin`;

DROP TABLE IF EXISTS `admin`.`t_admin_mdt_member`;
DROP TABLE IF EXISTS `admin`.`t_admin_mdt`;

-- MDT 编号函数与序列（仅 t_admin_mdt.mdt_no 使用）
DROP FUNCTION IF EXISTS `public`.`fn_generate_mdt_no`;
DELETE FROM `public`.`ywjg_sequence` WHERE `name` = 'public.seq_mdt_no';
