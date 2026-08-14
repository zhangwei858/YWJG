-- sql/init/01-database.sql
-- 创建数据库与应用用户
-- 执行: psql -U postgres -f sql/init/01-database.sql

-- 数据库（如已存在则跳过）
SELECT 'CREATE DATABASE medical_supervision'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'medical_supervision')\gexec

-- 应用连接用户（如已存在则跳过）
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'med_admin') THEN
        CREATE USER med_admin WITH PASSWORD 'MedAdmin@2026!';
    END IF;
END
$$;

GRANT ALL PRIVILEGES ON DATABASE medical_supervision TO med_admin;

-- 切换到目标数据库授 schema 权限
\connect medical_supervision
GRANT ALL ON SCHEMA public TO med_admin;
