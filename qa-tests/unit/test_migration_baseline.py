"""迁移 Runner baseline 自检单测：脚本对象提取口径 + force 开关解析。

对应审计批次 B1c（SHR-020：baseline 只登记不校验）。这里锁的是"提取哪些对象该存在"
的静态口径——它是整条闸门的判定依据，口径错了就等于闸门永远绿。真库存在性核对与
拒绝启动/豁免放行在 .logs/qa/b1c_verify.py 里对 3308 实跑。
"""
from __future__ import annotations

import pytest

from ywjg_common.migration import MigrationError, _created_objects, baseline_force_from_env


def objs(sql: str, default: str = "public") -> list[tuple[str, str]]:
    return _created_objects(sql, default_schema=default)


# =====================================================
# USE 跟踪与限定名
# =====================================================
def test_unqualified_name_follows_use():
    sql = "USE `admin`;\nCREATE TABLE IF NOT EXISTS `t_committee` (`id` BIGINT);"
    assert objs(sql) == [("admin", "t_committee")]


def test_qualified_name_overrides_use():
    sql = ("USE `admin`;\n"
           "CREATE TABLE IF NOT EXISTS `public`.`ywjg_sequence` (`name` VARCHAR(128));")
    assert objs(sql) == [("public", "ywjg_sequence")]


def test_use_switch_midway():
    sql = ("USE `public`;\nCREATE TABLE `a` (`id` INT);\n"
           "USE `quota`;\nCREATE TABLE `b` (`id` INT);")
    assert objs(sql) == [("public", "a"), ("quota", "b")]


def test_no_backticks_and_default_schema():
    assert objs("CREATE TABLE t_x (id INT)") == [("public", "t_x")]
    assert objs("CREATE TABLE t_x (id INT)", default="drg") == [("drg", "t_x")]


# =====================================================
# 对象类型：只认表/视图
# =====================================================
def test_view_is_captured():
    sql = "USE `drg`;\nCREATE OR REPLACE VIEW `v_case` AS SELECT 1;"
    assert objs(sql) == [("drg", "v_case")]


def test_index_trigger_procedure_are_not_tables():
    sql = (
        "USE `public`;\n"
        "CREATE INDEX idx_user ON sys_user (username);\n"
        "CREATE UNIQUE INDEX uq ON t (c);\n"
        "CREATE TRIGGER tr BEFORE INSERT ON `public`.`sys_user` FOR EACH ROW SET @x=1;\n"
        "CREATE PROCEDURE `public`.`p1`() BEGIN SELECT 1; END;\n"
    )
    assert objs(sql) == []


def test_fulltext_and_temporary_variants():
    assert objs("CREATE TEMPORARY TABLE `public`.`t_tmp` (a INT)") == [("public", "t_tmp")]


# =====================================================
# 噪声免疫：注释、字符串、分隔符块、重复
# =====================================================
def test_line_comment_and_hash_comment_ignored():
    sql = ("-- CREATE TABLE `fake1` (a INT);\n"
           "# CREATE TABLE `fake2` (a INT);\n"
           "/* CREATE TABLE `fake3` (a INT) */\n"
           "CREATE TABLE `real` (a INT COMMENT '本列不建表')")
    assert objs(sql) == [("public", "real")]


def test_column_comment_containing_create_table():
    sql = "CREATE TABLE `t` (`doc` VARCHAR(200) COMMENT '示例：CREATE TABLE `ghost` (a INT)');"
    assert objs(sql) == [("public", "t")]


def test_statements_inside_delimiter_block_are_parsed():
    sql = ("DELIMITER //\n"
           "CREATE PROCEDURE `public`.`p`() BEGIN CREATE TABLE `inner_t` (a INT); END//\n"
           "DELIMITER ;\n")
    # 过程体内部的 CREATE TABLE 是一条独立语句的开头以外的情形，不作为顶层对象登记
    assert objs(sql) == []


def test_duplicates_collapse_in_order():
    sql = ("CREATE TABLE IF NOT EXISTS `a` (x INT);\n"
           "CREATE TABLE IF NOT EXISTS `a` (x INT);\n"
           "CREATE TABLE `b` (x INT);")
    assert objs(sql) == [("public", "a"), ("public", "b")]


# =====================================================
# 开关解析（与各服务 main.py 的读法一致）
# =====================================================
@pytest.mark.parametrize("raw,expected", [
    (None, False), ("", False), ("   ", False),
    ("1", True), ("true", True), ("TRUE", True), ("yes", True), ("on", True),
    ("0", False), ("false", False), ("2", False),
])
def test_baseline_force_from_env(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv("MIGRATION_BASELINE_FORCE", raising=False)
    else:
        monkeypatch.setenv("MIGRATION_BASELINE_FORCE", raw)
    assert baseline_force_from_env() is expected


def test_baseline_from_env_rejects_non_integer(monkeypatch):
    from ywjg_common.migration import baseline_from_env

    monkeypatch.setenv("MIGRATION_BASELINE", "abc")
    with pytest.raises(MigrationError):
        baseline_from_env()
    monkeypatch.setenv("MIGRATION_BASELINE", "")
    assert baseline_from_env() is None
    monkeypatch.setenv("MIGRATION_BASELINE", "3")
    assert baseline_from_env() == 3
