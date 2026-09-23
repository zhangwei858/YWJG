"""sql 包初始化。

本目录集中管理所有原生 SQL（严禁 ORM）。每个模块对应一组 SQL 常量。
所有 SQL 必须使用参数化查询（ywjg_common.sqlbind 渲染的 $1/$2 MySQL 占位符），禁止字符串拼接。
"""
