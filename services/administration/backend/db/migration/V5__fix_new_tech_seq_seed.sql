-- ADMIN-015 补充：admin.seq_new_tech_no 序列初值越过存量编号
-- 背景：V4 引入 fn_nextval 生成 NT+YYYYMMDD+流水，但存量数据（旧 COUNT+1 方案产生的编号，
-- 含软删行）未计入序列初值，新建申请会与历史 apply_no 撞唯一键。
-- 处理：取存量编号最大流水号（含软删行），将序列推进到该值。
UPDATE `public`.`ywjg_sequence` s
  JOIN (
      SELECT COALESCE(MAX(CAST(RIGHT(apply_no, 4) AS UNSIGNED)), 0) AS mx
        FROM `admin`.`t_admin_new_tech`
       WHERE apply_no LIKE 'NT%'
  ) m
   SET s.current_value = GREATEST(s.current_value, m.mx)
 WHERE s.`name` = 'admin.seq_new_tech_no';
