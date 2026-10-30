"""同步/导入共用的取值语义：字段转换、目标列类型折算、水位存取。

抽出来的原因（DF-017 / DF-002 同一病灶）：转换与类型口径原先在 sync_runner 与
file_importer 各写一份，导入路径连 transform 都没读，"配置里写了什么"和"落库是什么"
两套答案。这里是一份权威，纯函数、无 DB，可直接单测。
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal, InvalidOperation

# DF-017：transform_type 的可实现集合。dict（值域字典）没有可实现的后端语义——
# df_field_map.value_map_id 指向 df_value_map 的**单行**（该行同时含 source_value 与
# std_code），无法表达"一个源值域 → 一套标准码"的映射关系；配置入口按不支持拒绝（422），
# 引擎不再静默按 direct 处理。功能去留归产品口径（见 status/data-front.md DF-017 备注）。
SUPPORTED_TRANSFORMS = ("direct", "trim", "upper", "lower", "encrypt")


class ValueOpError(ValueError):
    """配置或数据不符合取值口径（交给上层定 422 / 行级错误回执）。"""


def validate_transform(kind: str | None) -> str:
    t = (kind or "direct").strip().lower()
    if t not in SUPPORTED_TRANSFORMS:
        raise ValueOpError(
            f"不支持的 transform_type: {kind!r}，可选 {SUPPORTED_TRANSFORMS}")
    return t


def apply_transform(value, kind: str | None, *, encryptor=None):
    """按配置的转换类型处理取值；encrypt 需要调用方注入加密器（避免本模块持有密钥）。

    空值一律原样返回（不落 '' 的密文）：密文非空意味着"这条有敏感值"，
    把空串加密入库会让下游解密出一个空值却以为是真值。
    """
    t = validate_transform(kind)
    if value is None or t == "direct":
        return value
    if t == "encrypt":
        if isinstance(value, str) and value == "":
            return value
        if encryptor is None:
            raise ValueOpError("transform=encrypt 未提供加密器")
        return encryptor(str(value))
    text = str(value)
    if t == "trim":
        return text.strip()
    if t == "upper":
        return text.strip().upper()
    return text.strip().lower()


# ---------------- 目标列类型折算（导入路径：把文件里的文本折成列能收的值） ----------------

_DATE_KEYS = ("date", "timestamp", "datetime", "time")
_NUMBER_KEYS = ("int", "decimal", "numeric", "float", "double", "real", "number")

_ISO_LIKE = ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
             "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y/%m/%d",
             "%d/%m/%Y", "%m/%d/%Y")


def coerce_to_column(value, data_type: str | None, column: str):
    """把取值折成目标列真正能收的形态。

    改前是"文本原样交给 MySQL"：非严格模式下 '12,000' 落 DECIMAL 变成 12 并只发 warning，
    导入回执显示成功、库里却是错值——静默改数比拒收严重。

    规则：
    - 日期/数字列：空串→NULL（'' 进 DATE 列在严格模式下本就是错误），其余严格解析，
      解析失败即行级错误；已经是 date/datetime/数值类型的值（源库驱动给的就是类型值）原样通过
    - 字符类列：**原样保留**，包括前后空白。这里不做 trim——trim 是 transform_type 的语义，
      由配置显式声明；把空白悄悄抹掉等于引擎替业务改了数据
    """
    if value is None:
        return None
    t = (data_type or "").lower()
    is_date = any(k in t for k in _DATE_KEYS)
    is_number = any(k in t for k in _NUMBER_KEYS)
    if not (is_date or is_number):
        return value
    if isinstance(value, (dt.date, dt.datetime)):
        if is_date:
            return value
        raise ValueOpError(f"{column} 是数值列，收到日期值 {value!r}")
    if isinstance(value, (int, float, Decimal)):
        if is_number:
            return value
        raise ValueOpError(f"{column} 是日期列，收到数值 {value!r}")
    text = value.strip() if isinstance(value, str) else str(value).strip()
    if text == "":
        return None
    return _parse_datetime(text, column) if is_date else _parse_number(text, column)


def _parse_datetime(text: str, column: str) -> dt.datetime:
    normalized = text.replace("T", " ")
    for fmt in _ISO_LIKE:
        try:
            return dt.datetime.strptime(normalized, fmt)
        except ValueError:
            continue
    try:
        return dt.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueOpError(f"{column} 不是合法日期: {text!r}") from exc


def _parse_number(text: str, column: str) -> Decimal:
    cleaned = text.replace(",", "").replace("，", "")
    try:
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueOpError(f"{column} 不是合法数值: {text!r}") from exc


# ---------------- 水位存取（DF-002：字符串比较把新旧判反） ----------------

def dump_value(value) -> str | None:
    """水位/游标的入库文本：日期用统一 ISO 形态，其余 str()。"""
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S.%f") if value.microsecond else \
            value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, dt.date):
        return value.strftime("%Y-%m-%d")
    return str(value)


def cast_value(text: str | None, src_type: str | None):
    """把 df_watermark 里的文本还原成源库可比较的绑定值。

    按映射登记的**源列类型**判定：日期列必须绑日期，否则 `'2026-1-9' > '2025-12-31'`
    这种字典序判据会把 1 月 9 日判成比上一年 12 月 31 日更早，增量要么永不推进、要么跳段。
    文本与声明类型不符（源端改过类型 / 水位被手工改脏）直接报错，不退回字符串比较——
    退回就是把已知的漏数条件重新装上。
    """
    if text is None or text == "":
        return None
    t = (src_type or "").lower()
    if any(k in t for k in _DATE_KEYS):
        try:
            return _parse_datetime(text, "水位字段")
        except ValueOpError as exc:
            raise ValueError(f"水位值无法按日期还原: {exc}") from exc
    if any(k in t for k in _NUMBER_KEYS):
        try:
            return Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(f"水位值无法按数值还原: {text!r}") from exc
    return text
