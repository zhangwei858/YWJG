-- task-021 审核修复（高危项）：共享函数 fn_generate_survey_code 的序列引用加 schema 限定
-- 背景：V1 基线中该函数体为 NEXTVAL('satisfaction_survey_id_seq')，未限定 schema；
--       序列实际为 admin.satisfaction_survey_id_seq（owner: administration，见其 V1）。
--       未限定引用依赖调用方 search_path 含 admin 才能解析（真实库默认 search_path
--       为 "$user",public，非 administration 会话调用必然失败），属源库既有隐患。
--       按「共享函数冗余分发」约定，本脚本在 5 个服务中内容一致、幂等可重放。
CREATE OR REPLACE FUNCTION public.fn_generate_survey_code()
RETURNS text
LANGUAGE plpgsql
AS $function$
BEGIN
  RETURN 'SAT' || TO_CHAR(NOW(), 'YYYYMMDDHH24MISS')
      || LPAD((NEXTVAL('admin.satisfaction_survey_id_seq'))::text, 4, '0');
END;
$function$;
