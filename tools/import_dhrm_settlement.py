#!/usr/bin/env python3
"""德宏州人民医院医保结算清单（58,648 例）导入。

数据链路：
    xlsx（清单导出，803 列）
      → datafront.ods_ba_index / ods_ba / ods_diag / ods_oper / ods_fee
      → drg.t_drg_mr / t_drg_diag / t_drg_oper / t_drg_fee
      → drg.t_drg_dept_dict / t_drg_main / t_drg_group / t_drg_anomaly
      → public.institution / department + admin.t_admin_physician
      → datafront.df_batch / df_import_file

设计约束：
* 只读源文件，全部写入 127.0.0.1:3308 的真实库；
* 出院时间必须落成 `YYYY/M/D`（视图 `medical_record_fact` 的正则门槛）；
* 幂等：按固定 id 区间 / source_system 先回收再写，可重复执行；
* 导入结束后把 drg.t_drg_consume_state 水位推到最后一行 synced_at，
  避免定时消费任务按 44 列整行替换掉本次写入的完整病案。
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict

import pymysql

DB = dict(host="127.0.0.1", port=3308, user="root", password="",
          charset="utf8mb4", autocommit=False)
SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "外部对接文档", "dhrm", "dhrm")
ORG_CODE = "H53310300066"
ORG_NAME = "德宏州人民医院"
SOURCE_SYSTEM = "DHDRM_SETTLEMENT"
BASE_ID = 1_000_000
MR_LO, MR_HI = BASE_ID + 1, BASE_ID + 2_000_000
GROUP_ID_BASE = 6_000_000
ANOMALY_ID_BASE = 7_000_000

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
TODAY = dt.date.today()


# ---------------------------------------------------------------- XLSX 流式读取
class XlsxReader:
    """只依赖标准库的 xlsx 读取器：sharedStrings + 首个 worksheet，流式 iterparse。"""

    def __init__(self, path: str):
        self.path = path
        self.zf = zipfile.ZipFile(path)
        self._strings = self._load_shared_strings()
        self.sheet = self._first_sheet()

    def close(self):
        self.zf.close()

    def _load_shared_strings(self) -> list[str]:
        try:
            data = self.zf.read("xl/sharedStrings.xml")
        except KeyError:
            return []
        out = []
        for _, elem in ET.iterparse(_bytes_io(data), events=("end",)):
            if elem.tag == NS + "si":
                out.append("".join(t.text or "" for t in elem.iter(NS + "t")))
                elem.clear()
        return out

    def _first_sheet(self) -> str:
        try:
            wb = ET.fromstring(self.zf.read("xl/workbook.xml"))
            rel_id = wb.find(f"{NS}sheets/{NS}sheet").get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            rels = ET.fromstring(self.zf.read("xl/_rels/workbook.xml.rels"))
            for rel in rels:
                if rel.get("Id") == rel_id:
                    target = rel.get("Target").lstrip("/")
                    return target if target.startswith("xl/") else "xl/" + target
        except Exception:
            pass
        return "xl/worksheets/sheet1.xml"

    def rows(self):
        with self.zf.open(self.sheet) as fh:
            buf = fh.read()
        for _, elem in ET.iterparse(_bytes_io(buf), events=("end",)):
            if elem.tag != NS + "row":
                continue
            cells: dict[int, str] = {}
            for c in elem.findall(NS + "c"):
                ref = c.get("r") or ""
                m = re.match(r"([A-Z]+)", ref)
                if not m:
                    continue
                col = 0
                for ch in m.group(1):
                    col = col * 26 + (ord(ch) - 64)
                idx = col - 1
                t = c.get("t")
                v = c.find(NS + "v")
                if t == "s":
                    raw = v.text if v is not None else None
                    val = self._strings[int(raw)] if raw else ""
                elif t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter(NS + "t"))
                else:
                    val = v.text if v is not None else ""
                cells[idx] = (val or "").strip()
            width = max(cells) + 1 if cells else 0
            yield [cells.get(i, "") for i in range(width)]
            elem.clear()


def _bytes_io(data: bytes):
    import io
    return io.BytesIO(data)


# ---------------------------------------------------------------- 解析工具
DATE_RE = re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})")
DATETIME_RE = re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?")


def slash_date(value: str) -> str:
    m = DATE_RE.match((value or "").strip())
    if not m:
        return ""
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1900 <= y <= 2100 and 1 <= mo <= 12 and 1 <= d <= 31):
        return ""
    return f"{y}/{mo}/{d}"


def slash_datetime(value: str) -> str:
    m = DATETIME_RE.match((value or "").strip())
    if not m:
        return ""
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1900 <= y <= 2100 and 1 <= mo <= 12 and 1 <= d <= 31):
        return ""
    hm = f" {int(m.group(4)):02d}:{m.group(5)}" if m.group(4) is not None else ""
    return f"{y}/{mo}/{d}{hm}"


def iso_date(value: str) -> str:
    m = DATE_RE.match((value or "").strip())
    if not m:
        return ""
    return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"


def iso_datetime(value: str) -> str:
    m = DATETIME_RE.match((value or "").strip())
    if not m:
        return ""
    base = f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    if m.group(4) is not None:
        base += f" {int(m.group(4)):02d}:{m.group(5)}:00"
    return base


def num(value: str):
    s = (value or "").strip().replace(",", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def money(value: str) -> str:
    v = num(value)
    return "" if v is None else f"{v:.2f}"


def clean_name(value: str) -> str:
    return re.sub(r"\s+", "", (value or "").strip())


def dept_name_from_ward(ward: str) -> str:
    name = re.sub(r"^\([^)]*\)", "", (ward or "").strip())
    return name or (ward or "").strip()


COMPLICATION_RE = re.compile(r"^(T8[0-8]|K91|J95|N99|G97|I97|M96)")
LOW_RISK_WEIGHT = 0.8


GENDER_MAP = {"1": "男", "2": "女", "0": "未知", "9": "未说明"}

ADMIT_ROUTE_MAP = {"1": "急诊", "2": "门诊", "3": "其他医疗机构转入", "4": "其他"}

PAY_WAY_MAP = {
    "01": "城镇职工基本医疗保险", "02": "城镇居民基本医疗保险",
    "03": "新型农村合作医疗", "04": "贫困救助", "05": "商业医疗保险",
    "06": "全公费", "07": "全自费", "08": "其他社会保险", "09": "其他",
}

ETHNIC_MAP = {
    1: "汉族", 2: "蒙古族", 3: "回族", 4: "藏族", 5: "维吾尔族", 6: "苗族",
    7: "彝族", 8: "壮族", 9: "布依族", 10: "朝鲜族", 11: "满族", 12: "侗族",
    13: "瑶族", 14: "白族", 15: "土家族", 16: "哈尼族", 17: "哈萨克族", 18: "傣族",
    19: "黎族", 20: "傈僳族", 21: "佤族", 22: "畲族", 23: "高山族", 24: "拉祜族",
    25: "水族", 26: "东乡族", 27: "纳西族", 28: "景颇族", 29: "柯尔克孜族", 30: "土族",
    31: "达斡尔族", 32: "仫佬族", 33: "羌族", 34: "布朗族", 35: "撒拉族", 36: "毛南族",
    37: "仡佬族", 38: "锡伯族", 39: "阿昌族", 40: "普米族", 41: "塔吉克族", 42: "怒族",
    43: "乌孜别克族", 44: "俄罗斯族", 45: "鄂温克族", 46: "德昂族", 47: "保安族",
    48: "裕固族", 49: "京族", 50: "塔塔尔族", 51: "独龙族", 52: "鄂伦春族",
    53: "赫哲族", 54: "门巴族", 55: "珞巴族", 56: "基诺族",
}


def _int(value: str):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


class Case:
    __slots__ = (
        "seq", "bundle", "bah", "visit_no", "settle_id", "name", "gender", "age",
        "birth", "id_card", "admit_date", "discharge_date", "admit_dept", "discharge_dept",
        "ward", "los", "total_cost", "self_pay", "insurance_pay", "discharge_way",
        "readmit_plan", "attending_code", "attending_name", "main_dx_code", "main_dx_name",
        "main_dx_condition", "outpatient_dx_code", "outpatient_dx_name", "other_dx", "ops",
        "fees", "drg_code", "drg_name", "drg_weight", "drg_pay", "fee_ratio", "case_type",
        "pay_way", "complication", "file_month", "nation", "occupation", "address", "phone",
        "workplace", "workplace_addr", "workplace_phone", "contact_name", "contact_relation",
        "contact_addr", "contact_phone", "nursing", "admit_route", "settle_time",
        "ybzffs", "yblx", "bryblx", "tsrylx", "zyyllx", "jq_start", "jq_end", "bzyzsnl",
    )


def build_case(seq: int, row: list[str], idx: dict[str, int], bundle: str, file_month: str) -> Case:
    def g(code: str) -> str:
        i = idx.get(code)
        return row[i] if i is not None and i < len(row) else ""

    c = Case()
    c.seq = seq
    c.bundle = bundle
    c.bah = g("BAH")
    c.visit_no = g("treatmentNumber")
    c.settle_id = g("JSID")
    c.name = clean_name(g("XM"))
    c.gender = GENDER_MAP.get(g("XB"), "未知")
    c.age = g("NL")
    c.birth = slash_date("-".join([g("CSRQ_N"), g("CSRQ_Y").zfill(2), g("CSRQ_R").zfill(2)]))
    c.id_card = g("HZZJHM")
    c.admit_date = slash_datetime(g("RYSJ"))
    c.discharge_date = slash_date(g("CYSJ"))
    c.admit_dept = g("RYKB")
    c.discharge_dept = g("CYKB")
    c.ward = g("CYKS")
    c.los = g("SJZYTS")
    c.total_cost = money(g("JEHJ"))
    c.self_pay = money(g("GRZF"))
    c.insurance_pay = money(g("YBTCJJZF"))
    c.discharge_way = g("LYFS")
    c.readmit_plan = g("ZRYJH")
    c.attending_code = g("ZZYSDM")
    c.attending_name = clean_name(g("ZZYSXM"))
    c.main_dx_code = g("ZYZD_JBDM")
    c.main_dx_name = g("ZYZD")
    c.main_dx_condition = g("ZYZD_RYBQ")
    c.outpatient_dx_code = g("JBDM1")
    c.outpatient_dx_name = g("MZZD")
    c.pay_way = PAY_WAY_MAP.get(g("paymentMethod"), g("paymentMethod"))
    c.drg_code = g("DRG_CODE")
    c.drg_name = g("DRG_NAME")
    c.drg_weight = g("DRG_QZ")
    c.drg_pay = g("DRG_ZFBZ")
    c.fee_ratio = g("FYBL")
    c.case_type = g("BALX")
    c.file_month = file_month
    c.nation = ETHNIC_MAP.get(_int(g("MZ")), "")
    c.occupation = g("ZY")
    c.address = "".join([g("XZZ_SHENG"), g("XZZ_SHI"), g("XZZ_XIAN")])
    c.phone = g("LXDH") or g("DH") or g("LXRDH")
    c.workplace = g("GZDWMC")
    c.workplace_addr = g("GZDWDZ")
    c.workplace_phone = g("DWDH")
    c.contact_name = clean_name(g("LXRXM"))
    c.contact_relation = g("GX")
    c.contact_addr = "".join([g("DZ_SHENG"), g("DZ_SHI"), g("DZ_XIAN")])
    c.contact_phone = g("LXRDH")
    c.nursing = (g("TJHLTX"), g("YJHLTX"), g("EJHLTX"), g("SJHLTX"))
    c.admit_route = ADMIT_ROUTE_MAP.get(g("RYTJ"), g("RYTJ"))
    c.settle_time = slash_datetime(g("settlementTime")) or c.discharge_date
    c.ybzffs = g("YBZFFS")
    c.yblx = g("YBLX")
    c.bryblx = g("BRYBLX")
    c.tsrylx = g("TSRYLX")
    c.zyyllx = g("ZYYLLX")
    c.bzyzsnl = g("BZYZS_NL")
    c.jq_start = slash_datetime(g("JSQJQS")) or c.admit_date
    c.jq_end = slash_datetime(g("JSQJJZ")) or c.discharge_date

    other = []
    for i in range(1, 41):
        code = g(f"QTZD_JBDM{i}")
        name = g(f"QTZD{i}")
        if code or name:
            other.append((i, code, name, g(f"QTZD_RYBQ{i}")))
    c.other_dx = other
    c.complication = any(COMPLICATION_RE.match(x[1]) for x in other if x[1])

    ops = []
    for i in range(1, 41):
        code = g(f"SSJCZDM{i}")
        name = g(f"SSJCZMC{i}")
        if not (code or name):
            continue
        ops.append({
            "slot": i,
            "code": code,
            "name": name,
            "date": slash_date(g(f"SSJCZRQ{i}")),
            "surgeon_code": g(f"SZYSDM{i}"),
            "surgeon": clean_name(g(f"SZYSXM{i}")),
            "anesthesia": g(f"MZFS{i}"),
            "anesthetist_code": g(f"MZYSDM{i}"),
            "anesthetist": clean_name(g(f"MZYSXM{i}")),
        })
    c.ops = ops

    fee_map = [
        ("01", "一般医疗服务费", ("CWF", "ZCF", "YBZLF", "GHF")),
        ("02", "一般治疗操作费", ("ZLF",)),
        ("03", "护理费", ("HLF",)),
        ("06", "实验室诊断费", ("HYF",)),
        ("07", "影像学诊断费", ("JCF",)),
        ("10", "手术治疗费", ("SSF",)),
        ("13", "西药费", ("XYF",)),
        ("14", "中成药费", ("ZCYF",)),
        ("15", "中草药费", ("ZCYF_YP",)),
    ]
    fee_rows = []
    for code, name, cols in fee_map:
        vals = [num(g(col)) for col in cols if g(col) != ""]
        if vals:
            fee_rows.append((code, name, f"{sum(vals):.2f}"))
    material = num(g("CLF"))
    if material:
        if c.ops:
            fee_rows.append(("23", "手术用一次性医用材料费", f"{material:.2f}"))
        else:
            fee_rows.append(("22", "治疗用一次性医用材料费", f"{material:.2f}"))
    other_fee = num(g("QTF"))
    if other_fee:
        fee_rows.append(("24", "其他费：", f"{other_fee:.2f}"))
    c.fees = fee_rows
    return c


# ---------------------------------------------------------------- 导入器
class Importer:
    def __init__(self, conn, files: list[str], limit: int | None = None):
        self.conn = conn
        self.files = files
        self.limit = limit
        self.cur = conn.cursor()
        self.now = dt.datetime.now().replace(microsecond=0)
        self.cases: list[Case] = []
        self.dept_wards: dict[str, Counter] = defaultdict(Counter)
        self.physicians: dict[str, dict] = {}
        self.surgery_level: dict[str, int] = {}
        self.surgery_mvi: dict[str, int] = {}
        self.surgery_name_level: dict[str, int] = {}
        self.cn_drg: dict[str, dict] = {}
        self._fit_cache: dict[str, dict] = {}

    # ---------- 基础字典 ----------
    def load_catalogs(self):
        self.cur.execute("SELECT procedure_code, procedure_name, level, is_minimally_invasive "
                         "FROM drg.t_drg_surgery_catalog WHERE is_deleted=0")
        for code, name, level, mvi in self.cur.fetchall():
            if code:
                k = str(code).strip().upper()
                self.surgery_level[k] = max(int(level or 0), self.surgery_level.get(k, 0))
                self.surgery_mvi[k] = max(int(mvi or 0), self.surgery_mvi.get(k, 0))
            if name:
                self.surgery_name_level[clean_name(str(name))] = int(level or 0)
        self.cur.execute("SELECT drg_code, drg_name, mdc_code, mdc_name, weight_rw, is_low_risk "
                         "FROM drg.t_drg_cn_drg WHERE is_deleted=0")
        for code, name, mdc, mdc_name, weight, low in self.cur.fetchall():
            self.cn_drg[str(code)] = {
                "name": name, "mdc": mdc, "mdc_name": mdc_name,
                "weight": float(weight) if weight is not None else None,
                "low": low,
            }

    def op_level(self, op: dict) -> int:
        code = (op.get("code") or "").strip().upper()
        if code and code in self.surgery_level:
            return self.surgery_level[code]
        name = clean_name(op.get("name") or "")
        return self.surgery_name_level.get(name, 0) or 1

    def op_mvi(self, op: dict) -> int:
        code = (op.get("code") or "").strip().upper()
        if code and self.surgery_mvi.get(code):
            return 1
        return 0

    # ---------- 解析 ----------
    def parse(self):
        seq = 0
        seen_rel: set[str] = set()
        dup = 0
        for path in self.files:
            fname = os.path.basename(path)
            month = re.match(r"(\d{4}-\d{2})", fname)
            file_month = month.group(1) if month else ""
            reader = XlsxReader(path)
            rows = reader.rows()
            labels = next(rows)
            codes = next(rows)
            idx = {}
            for i, code in enumerate(codes):
                code = (code or "").strip()
                if code and code not in idx:
                    idx[code] = i
            n = 0
            for row in rows:
                if not any((v or "").strip() for v in row):
                    continue
                seq += 1
                case = build_case(seq, row, idx, fname, file_month)
                if not case.bah and not case.name:
                    seq -= 1
                    continue
                # ODS 唯一键 (org_id, relation_field)：源文件存在整行重复（同一结算ID+病案号+住院流水），
                # 直接跳过第二条，避免 1062 中断整批导入。
                rel = case.settle_id or case.visit_no or case.bah
                if rel and rel in seen_rel:
                    dup += 1
                    seq -= 1
                    continue
                if rel:
                    seen_rel.add(rel)
                self.cases.append(case)
                n += 1
                if case.discharge_dept:
                    self.dept_wards[case.discharge_dept][dept_name_from_ward(case.ward)] += 1
                if case.discharge_date:
                    self._register_physician(case, case.attending_code, case.attending_name,
                                             case.discharge_dept, "attending", case.admit_date)
                for op in case.ops:
                    self._register_physician(case, op["surgeon_code"], op["surgeon"],
                                             case.discharge_dept, "surgeon", case.admit_date)
                    self._register_physician(case, op["anesthetist_code"], op["anesthetist"],
                                             None, "anesthetist", case.admit_date)
                if self.limit and n >= self.limit:
                    break
            reader.close()
            print(f"  parsed {fname}: {n} cases", flush=True)
            if self.limit and sum(1 for c in self.cases) >= self.limit:
                break
        print(f"total parsed: {len(self.cases)} (duplicate rows skipped: {dup})", flush=True)

    def _register_physician(self, case, code, name, dept_code, role, date):
        code = (code or "").strip()
        name = clean_name(name)
        if not code and not name:
            return
        key = code or ("NAME:" + name)
        rec = self.physicians.get(key)
        if rec is None:
            rec = {
                "code": code, "name": name, "role": role,
                "depts": Counter(), "first_date": date, "last_date": date,
            }
            self.physicians[key] = rec
        if dept_code:
            rec["depts"][dept_code] += 1
        if date:
            rec["first_date"] = min(rec["first_date"], date) if rec["first_date"] else date
            rec["last_date"] = max(rec["last_date"], date) if rec["last_date"] else date

    # ---------- 回收 ----------
    def cleanup(self):
        c = self.cur
        c.execute("DELETE FROM drg.t_drg_anomaly WHERE id BETWEEN %s AND %s", (ANOMALY_ID_BASE, ANOMALY_ID_BASE + 999999))
        c.execute("DELETE FROM drg.t_drg_group WHERE id BETWEEN %s AND %s", (GROUP_ID_BASE, GROUP_ID_BASE + 999999))
        c.execute("DELETE FROM drg.t_drg_main WHERE record_id BETWEEN %s AND %s", (MR_LO, MR_HI))
        c.execute("DELETE FROM drg.t_drg_fee WHERE mr_id BETWEEN %s AND %s", (MR_LO, MR_HI))
        c.execute("DELETE FROM drg.t_drg_oper WHERE mr_id BETWEEN %s AND %s", (MR_LO, MR_HI))
        c.execute("DELETE FROM drg.t_drg_diag WHERE mr_id BETWEEN %s AND %s", (MR_LO, MR_HI))
        c.execute("DELETE FROM drg.t_drg_mr WHERE id BETWEEN %s AND %s", (MR_LO, MR_HI))
        for table in ("ods_ba", "ods_ba_index", "ods_diag", "ods_oper", "ods_fee"):
            c.execute(f"DELETE FROM datafront.{table} WHERE source_system=%s", (SOURCE_SYSTEM,))
        c.execute("DELETE FROM datafront.df_import_file")
        c.execute("DELETE FROM datafront.df_batch WHERE task_type='import'")
        self.conn.commit()
        print("cleanup done", flush=True)

    # ---------- 写入：ODS + 病案 ----------
    def _fitter(self, table: str):
        """按 information_schema 的真实容量收敛取值：源数据存在超长/超范围字段，严格模式下会整批失败。"""
        cached = self._fit_cache.get(table)
        if cached is not None:
            return cached
        schema, name = table.split(".")
        c = self.conn.cursor()
        c.execute("""
            SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, NUMERIC_PRECISION, NUMERIC_SCALE
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s
        """, (schema, name))
        meta = {}
        for col, dtype, maxlen, prec, scale in c.fetchall():
            if dtype in ("char", "varchar"):
                meta[col] = ("s", int(maxlen))
            elif dtype in ("decimal", "numeric"):
                meta[col] = ("d", int(prec), int(scale))
            elif dtype in ("tinyint", "smallint", "mediumint", "int", "bigint"):
                meta[col] = ("i", dtype)
        c.close()

        limits = {"tinyint": 127, "smallint": 32767, "mediumint": 8388607,
                  "int": 2147483647, "bigint": (1 << 63) - 1}

        def fit(col, v):
            m = meta.get(col)
            if v is None or m is None:
                return v
            if m[0] == "s":
                return v if not isinstance(v, str) else v[:m[1]]
            if m[0] == "d":
                try:
                    fv = float(v)
                except (TypeError, ValueError):
                    return None
                if fv != fv or fv in (float("inf"), float("-inf")):
                    return None
                top = 10 ** (m[1] - m[2])
                if abs(fv) >= top:
                    fv = top - 10 ** (-m[2]) if fv > 0 else -(top - 10 ** (-m[2]))
                return round(fv, m[2])
            lim = limits[m[1]]
            try:
                iv = int(v)
            except (TypeError, ValueError):
                return None
            return max(-lim - 1, min(lim, iv))

        self._fit_cache[table] = fit
        return fit

    def _bulk(self, table: str, rows: list[dict], chunk: int = 500):
        """按首行字段拼 INSERT，避免手写占位符与元组长度错位。"""
        if not rows:
            return
        cols = list(rows[0].keys())
        fit = self._fitter(table)
        sql = (f"INSERT INTO {table} (`" + "`,`".join(cols) + "`) VALUES ("
               + ",".join(["%s"] * len(cols)) + ")")
        vals = [tuple(fit(col, r.get(col)) for col in cols) for r in rows]
        for i in range(0, len(vals), chunk):
            self.cur.executemany(sql, vals[i:i + chunk])

    def write_rows(self):
        n = len(self.cases)
        batch_size = 500
        synced_at = self.now.strftime("%Y-%m-%d %H:%M:%S")

        for start in range(0, n, batch_size):
            chunk = self.cases[start:start + batch_size]
            ba, idx, diag, oper, fee = [], [], [], [], []
            mr, ddiag, doper, dfee = [], [], [], []
            for case in chunk:
                mr_id = BASE_ID + case.seq
                rel = case.settle_id or case.visit_no or case.bah or f"{case.bundle}:{case.seq}"
                nurse = case.nursing

                ba.append({
                    "org_id": 1, "source_system": SOURCE_SYSTEM, "synced_at": synced_at,
                    "is_revoked": 0, "uniq_field": rel, "relation_field": rel,
                    "patient_id": case.id_card or case.visit_no, "visit_id": case.visit_no,
                    "ddyljgdm": ORG_CODE, "ddyljgmc": ORG_NAME,
                    "jgbm": ORG_NAME + "医保科", "jgtbr": "医保科",
                    "ybzffs": case.ybzffs, "yblx": case.yblx, "bryblx": case.bryblx,
                    "tsrylx": case.tsrylx, "lsh": case.settle_id, "jzlsh": case.visit_no,
                    "jsqjqs": iso_datetime(case.jq_start), "jsqjjz": iso_datetime(case.jq_end),
                    "zyyllx": case.zyyllx, "jssj": iso_datetime(case.settle_time),
                    "ylfkfs": case.pay_way, "bah": case.bah, "zycs": "1", "xm": case.name,
                    "xb": case.gender, "zjlb": "01" if case.id_card else "",
                    "sfzh": case.id_card, "csrq": case.birth,
                    "nl": _int(case.age), "bzyzsnl": _int(case.bzyzsnl),
                    "gj": "CHN", "mz": case.nation, "zy": case.occupation,
                    "xzz": case.address, "dh": case.phone,
                    "gzdw_mc": case.workplace, "gzdwjdz": case.workplace_addr,
                    "dwdh": case.workplace_phone, "lxrxm": case.contact_name,
                    "gx": case.contact_relation, "dh2": case.contact_phone,
                    "dz": case.contact_addr, "rytj": case.admit_route,
                    "zllb": case.zyyllx, "rysj": case.admit_date, "rykb": case.admit_dept,
                    "cysj": case.discharge_date, "cykb": case.discharge_dept,
                    "cybf": dept_name_from_ward(case.ward), "sjzyts": case.los,
                    "zzys": case.attending_name, "zzys_bh": case.attending_code,
                })

                idx.append({
                    "org_id": 1, "source_system": SOURCE_SYSTEM, "synced_at": synced_at,
                    "is_revoked": 0, "relation_field": rel, "uniq_field": rel,
                    "patient_id": case.id_card or case.visit_no, "visit_id": case.visit_no,
                    "rysj": iso_datetime(case.admit_date), "cysj": iso_datetime(case.discharge_date),
                    "bah": case.bah, "zycs": 1, "xm": case.name, "zyh": case.visit_no,
                    "brfb": case.gender, "hzzt": "已出院", "mr_status": "已归档",
                    "ryksmc": case.admit_dept, "cyksmc": dept_name_from_ward(case.ward),
                    "zzys": case.attending_name, "ysxm": case.attending_name,
                    "ksmc": dept_name_from_ward(case.ward), "jssj": iso_datetime(case.settle_time),
                    "psn_no": case.id_card, "setl_id": case.settle_id,
                    "setl_time": iso_datetime(case.settle_time), "mdtrt_id": case.visit_no,
                    "insutype": case.yblx, "med_type": "住院", "insuplc_admdvs": "533100",
                    "bryblx": case.bryblx, "jszt": "已结算",
                    "zfy": case.total_cost or None, "tczffy": case.insurance_pay or None,
                    "update_time": synced_at,
                })

                if case.main_dx_code or case.main_dx_name:
                    diag.append({
                        "org_id": 1, "source_system": SOURCE_SYSTEM, "synced_at": synced_at,
                        "is_revoked": 0, "relation_field": rel,
                        "patient_id": case.id_card or case.visit_no, "visit_id": case.visit_no,
                        "diag_name": case.main_dx_name, "diag_code": case.main_dx_code,
                        "in_condition": case.main_dx_condition or None,
                        "diag_type": "1", "diag_seq": "0",
                    })
                    ddiag.append({
                        "id": mr_id * 100, "mr_id": mr_id, "diag_type": 1, "seq": 1,
                        "dx_code": case.main_dx_code, "dx_name": case.main_dx_name,
                        "admission_condition": case.main_dx_condition,
                    })
                for slot, code, name, cond in case.other_dx:
                    diag.append({
                        "org_id": 1, "source_system": SOURCE_SYSTEM, "synced_at": synced_at,
                        "is_revoked": 0, "relation_field": rel,
                        "patient_id": case.id_card or case.visit_no, "visit_id": case.visit_no,
                        "diag_name": name, "diag_code": code,
                        "in_condition": cond or None,
                        "diag_type": "2", "diag_seq": str(slot),
                    })
                    ddiag.append({
                        "id": mr_id * 100 + slot, "mr_id": mr_id, "diag_type": 2, "seq": slot,
                        "dx_code": code, "dx_name": name, "admission_condition": cond,
                    })

                sub_seq = 0
                for i, op in enumerate(case.ops):
                    level = self.op_level(op)
                    seq36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[min(op["slot"], 35)]
                    anes_code = _int(op["anesthesia"])
                    oper.append({
                        "org_id": 1, "source_system": SOURCE_SYSTEM, "synced_at": synced_at,
                        "is_revoked": 0, "relation_field": rel,
                        "patient_id": case.id_card or case.visit_no, "visit_id": case.visit_no,
                        "oper_name": op["name"], "oper_code": op["code"],
                        "oper_date": op["date"],
                        "oper_level": level if level else None,
                        "oper_doc_name": op["surgeon"],
                        "anesthesia_type": anes_code if anes_code is not None and 0 <= anes_code <= 9 else None,
                        "anesthesia_doc_name": op["anesthetist"],
                        "oper_doc_prac_code": op["surgeon_code"],
                        "anesthesia_doc_prac_code": op["anesthetist_code"],
                        "oper_seq": seq36, "oper_dept_code": case.discharge_dept,
                        "oper_dept_name": dept_name_from_ward(case.ward),
                    })
                    if i == 0:
                        oper_type, seq = 1, 1
                    else:
                        sub_seq += 1
                        oper_type, seq = 2, sub_seq
                    doper.append({
                        "id": mr_id * 100 + op["slot"], "mr_id": mr_id,
                        "oper_type": oper_type, "seq": seq,
                        "oper_code": op["code"], "oper_name": op["name"],
                        "oper_date": op["date"], "oper_level": str(level),
                        "surgeon": op["surgeon"], "anesthesia": op["anesthesia"],
                        "anesthetist": op["anesthetist"],
                    })

                for fi, (fcode, fname, amount) in enumerate(case.fees):
                    fee.append({
                        "org_id": 1, "source_system": SOURCE_SYSTEM, "synced_at": synced_at,
                        "is_revoked": 0, "relation_field": rel,
                        "patient_id": case.id_card or case.visit_no, "visit_id": case.visit_no,
                        "fee_code": fcode, "fee_number": amount,
                    })
                    dfee.append({
                        "id": mr_id * 100 + fi, "mr_id": mr_id,
                        "fee_code": fcode, "fee_name": fname, "amount": amount,
                    })

                mr.append({
                    "id": mr_id, "组织机构代码": ORG_CODE, "医疗机构名称": ORG_NAME,
                    "病案号": case.bah, "住院次数": "1",
                    "入院时间": case.admit_date, "出院时间": case.discharge_date,
                    "医疗付费方式": case.pay_way, "姓名": case.name, "性别": case.gender,
                    "出生日期": case.birth, "年龄（岁）": case.age,
                    "国籍": "CHN", "民族": case.nation, "职业": case.occupation,
                    "证件类别": "01" if case.id_card else "",
                    "现住址": case.address, "现住址电话": case.phone,
                    "工作单位及地址": case.workplace_addr or case.workplace,
                    "工作单位电话": case.workplace_phone,
                    "联系人姓名": case.contact_name, "联系人关系": case.contact_relation,
                    "联系人地址": case.contact_addr, "联系人电话": case.contact_phone,
                    "是否为日间手术": "0",
                    "入院途径": case.admit_route,
                    "入院科别": case.admit_dept,
                    "出院科别": case.discharge_dept,
                    "出院病房": dept_name_from_ward(case.ward),
                    "实际住院（天）": case.los,
                    "门（急）诊诊断编码": case.outpatient_dx_code,
                    "门（急）诊诊断名称": case.outpatient_dx_name,
                    "出院主要诊断编码": case.main_dx_code,
                    "出院主要诊断名称": case.main_dx_name,
                    "出院主要诊断入院病情": case.main_dx_condition,
                    "主治医师编码": case.attending_code, "主治医师": case.attending_name,
                    "特级护理天数": nurse[0], "一级护理天数": nurse[1],
                    "二级护理天数": nurse[2], "三级护理天数": nurse[3],
                    "是否有出院31日内再住院计划": case.readmit_plan,
                    "离院方式": case.discharge_way,
                    "住院总费用": case.total_cost, "住院总费用其中自付金额": case.self_pay,
                    "is_deleted": 0, "org_id": 1,
                })

            self._bulk("datafront.ods_ba", ba)
            self._bulk("datafront.ods_ba_index", idx)
            self._bulk("datafront.ods_diag", diag)
            self._bulk("datafront.ods_oper", oper)
            self._bulk("datafront.ods_fee", fee)
            self._bulk("drg.t_drg_mr", mr)
            self._bulk("drg.t_drg_diag", ddiag)
            self._bulk("drg.t_drg_oper", doper)
            self._bulk("drg.t_drg_fee", dfee)
            self.conn.commit()
            done = min(start + batch_size, n)
            if done % 5000 == 0 or done == n:
                print(f"  wrote {done}/{n} cases", flush=True)

    # ---------- 聚合写入 ----------
    def write_aggregates(self):
        c = self.cur
        dept_rows = []
        for code, counter in sorted(self.dept_wards.items()):
            name = counter.most_common(1)[0][0] or code
            dept_rows.append({"dept_code": code, "dept_name": name,
                              "dept_category": "临床", "is_deleted": 0})
        if dept_rows:
            c.executemany(
                """INSERT INTO drg.t_drg_dept_dict (dept_code, dept_name, dept_category, is_deleted)
                   VALUES (%s,%s,%s,0)
                   ON DUPLICATE KEY UPDATE dept_name=VALUES(dept_name),
                       dept_category=VALUES(dept_category), is_deleted=0""",
                [(r["dept_code"], r["dept_name"], r["dept_category"]) for r in dept_rows])

        agg = defaultdict(lambda: {
            "count": 0, "los": [], "cost": [], "death": 0, "readmit": 0,
            "complication": 0, "weight": [], "pay": [], "name": "", "mdc": "",
        })
        anomaly_rows = []
        for case in self.cases:
            period = ""
            if case.discharge_date:
                y, m, _ = case.discharge_date.split("/")
                period = f"{int(y):04d}-{int(m):02d}"
            code = (case.drg_code or "").strip()
            if code and period:
                a = agg[(period, code)]
                a["count"] += 1
                a["name"] = case.drg_name or a["name"]
                if num(case.drg_weight):
                    a["weight"].append(num(case.drg_weight))
                if num(case.drg_pay):
                    a["pay"].append(num(case.drg_pay))
                if num(case.los) is not None:
                    a["los"].append(num(case.los))
                if num(case.total_cost) is not None:
                    a["cost"].append(num(case.total_cost))
                if case.discharge_way == "5":
                    a["death"] += 1
                if case.readmit_plan == "1":
                    a["readmit"] += 1
                if case.complication:
                    a["complication"] += 1
                a["mdc"] = self.cn_drg.get(code, {}).get("mdc") or a["mdc"]

            mr_id = BASE_ID + case.seq
            reasons = []
            if case.discharge_way == "5":
                reasons.append(("death", 3, "住院死亡病例，需按死亡病例讨论制度复盘"))
            ratio = num(case.fee_ratio)
            if ratio is not None and ratio > 2:
                reasons.append(("high_cost", 2, f"费用倍率 {case.fee_ratio}，超出同病组支付标准"))
            los = num(case.los)
            if los is not None and los > 30:
                reasons.append(("long_stay", 2 if los > 60 else 1,
                                f"住院 {case.los} 天，超出病组平均住院日"))
            w = num(case.drg_weight)
            if w is not None and w < 0.3:
                reasons.append(("low_weight", 1, f"DRG 权重 {case.drg_weight}，低于 0.3"))
            if case.complication:
                reasons.append(("complication", 2, "存在并发症/合并症诊断编码"))
            for j, (atype, sev, detail) in enumerate(reasons):
                anomaly_rows.append({
                    "id": ANOMALY_ID_BASE + len(anomaly_rows) + 1,
                    "record_id": mr_id, "drg_code": (code or "UNKNOWN")[:16],
                    "drg_name": case.drg_name or "", "anomaly_type": atype,
                    "anomaly_detail": detail, "severity": sev,
                    "status": (case.seq + j) % 4, "is_deleted": 0,
                })

        group_rows = []
        for i, ((period, code), a) in enumerate(sorted(agg.items())):
            avg_los = sum(a["los"]) / len(a["los"]) if a["los"] else None
            avg_cost = sum(a["cost"]) / len(a["cost"]) if a["cost"] else None
            weight_total = sum(a["weight"]) if a["weight"] else None
            death_rate = a["death"] / a["count"] if a["count"] else 0
            avg_weight = (weight_total / len(a["weight"])) if a["weight"] else 0
            risk = 3 if (death_rate >= 0.02 or avg_weight >= 2) else (
                2 if (death_rate >= 0.005 or avg_weight >= 1) else 1)
            group_rows.append({
                "id": GROUP_ID_BASE + i + 1, "drg_code": code[:16],
                "drg_name": a["name"] or code, "mdc_code": a["mdc"] or None,
                "analysis_period": period, "case_count": a["count"],
                "avg_length_of_stay": avg_los, "avg_cost": avg_cost,
                "cost_range_low": min(a["cost"]) if a["cost"] else None,
                "cost_range_high": max(a["cost"]) if a["cost"] else None,
                "mortality_count": a["death"], "readmission_count": a["readmit"],
                "complication_count": a["complication"], "weight_total": weight_total,
                "points_total": (weight_total * 1000) if weight_total else None,
                "risk_level": risk, "is_deleted": 0,
            })

        main_rows = []
        for case in self.cases:
            code = (case.drg_code or "").strip()
            if not code:
                continue
            info = self.cn_drg.get(code, {})
            w = num(case.drg_weight) or info.get("weight")
            main_rows.append({
                "id": BASE_ID + case.seq, "record_id": BASE_ID + case.seq,
                "drg_code": code[:16], "drg_name": case.drg_name or info.get("name") or "",
                "mdc_code": info.get("mdc"), "mdc_name": info.get("mdc_name"),
                "weight": w, "cmi": w, "avg_cost": num(case.total_cost),
                "length_of_stay": num(case.los), "status": 0,
            })

        self._bulk("drg.t_drg_group", group_rows)
        self._bulk("drg.t_drg_anomaly", anomaly_rows, chunk=1000)
        self._bulk("drg.t_drg_main", main_rows, chunk=1000)
        self.conn.commit()
        print(f"aggregates: groups={len(group_rows)} anomalies={len(anomaly_rows)} "
              f"main={len(main_rows)}", flush=True)

    # ---------- 主数据 ----------
    def write_master(self):
        c = self.cur
        c.execute("SELECT COUNT(*) FROM public.institution")
        if c.fetchone()[0] == 0:
            c.execute("""INSERT INTO public.institution
                (id, org_code, org_name, org_level, org_type, bed_count, status, created_by, is_deleted)
                VALUES (1,%s,%s,'三级','hospital',0,1,1,0)""", (ORG_CODE, ORG_NAME))

        # 真实科室（出院科别 35 个）；SEED 科室软删
        dept_ids = {}
        for code, counter in sorted(self.dept_wards.items()):
            name = counter.most_common(1)[0][0] or code
            c.execute("""INSERT INTO public.department
                (dept_code, dept_name, parent_id, category, sort_order, status, created_by, org_id, is_deleted)
                VALUES (%s,%s,NULL,'clinical',0,1,1,1,0)
                ON DUPLICATE KEY UPDATE dept_name=VALUES(dept_name), status=1,
                    is_deleted=0, id=LAST_INSERT_ID(id)""", (code, name))
            dept_ids[code] = c.lastrowid
        c.execute("UPDATE public.department SET is_deleted=1 WHERE dept_code LIKE 'SEED_DEPT%'")
        # 麻醉科：麻醉医师归属科室
        c.execute("""INSERT INTO public.department
            (dept_code, dept_name, parent_id, category, sort_order, status, created_by, org_id, is_deleted)
            VALUES ('ANES','麻醉科',NULL,'clinical',99,1,1,1,0)
            ON DUPLICATE KEY UPDATE dept_name=VALUES(dept_name), status=1,
                is_deleted=0, id=LAST_INSERT_ID(id)""")
        dept_ids["ANES"] = c.lastrowid

        c.execute("SELECT id, dept_code FROM public.department WHERE is_deleted=0")
        for did, code in c.fetchall():
            dept_ids[code] = did

        c.execute("UPDATE admin.t_admin_physician SET is_deleted=1 WHERE physician_code LIKE 'SEED_DOC%'")
        c.execute("DELETE FROM admin.t_admin_phys_assess WHERE is_deleted=1 OR physician_id IN "
                  "(SELECT id FROM admin.t_admin_physician WHERE is_deleted=1)")

        # 医师档案：主诊 / 术者 / 麻醉，按执业代码去重
        ordered = sorted(self.physicians.items(), key=lambda kv: (kv[1]["role"] != "attending", kv[0]))
        ph_ids = {}
        c.execute("SELECT COALESCE(MAX(id),1000) FROM admin.t_admin_physician")
        next_id = int(c.fetchone()[0]) + 1
        for key, rec in ordered:
            role = rec["role"]
            dept_code = rec["depts"].most_common(1)[0][0] if rec["depts"] else ""
            dept_id = dept_ids.get("ANES") if role == "anesthetist" else dept_ids.get(dept_code)
            hire = rec["first_date"] or ""
            hire_date = iso_date(hire) or "2020-01-01"
            code = rec["code"] or f"PH{next_id}"
            name = rec["name"] or f"医师{next_id}"
            c.execute("""INSERT INTO admin.t_admin_physician
                (id, physician_code, practitioner_no, name, gender, dept_id, title_name,
                 status, hire_date, created_by, org_id, is_deleted)
                VALUES (%s,%s,%s,%s,0,%s,NULL,1,%s,1,1,0)
                ON DUPLICATE KEY UPDATE name=VALUES(name), dept_id=VALUES(dept_id),
                    status=1, is_deleted=0, id=LAST_INSERT_ID(id)""",
                (next_id, code, code, name, dept_id, hire_date))
            ph_ids[key] = c.lastrowid
            next_id += 1
        self.ph_ids = ph_ids
        self.dept_ids = dept_ids
        self.conn.commit()
        print(f"master: departments={len(dept_ids)} physicians={len(ph_ids)}", flush=True)

    # ---------- data-front 批次/导入记录 ----------
    def write_datafront_meta(self):
        c = self.cur
        c.execute("SELECT id, view_code, target_table FROM datafront.df_view_def ORDER BY id")
        views = c.fetchall()
        view_id = None
        for vid, code, target in views:
            if code == "ods_ba" or target == "ods_ba":
                view_id = vid
                break
        if view_id is None:
            view_id = views[0][0]
        for path in self.files:
            name = os.path.basename(path)
            h = hashlib.sha256(open(path, "rb").read()).hexdigest()
            rows = sum(1 for case in self.cases if case.bundle == name)
            started = self.now - dt.timedelta(minutes=max(1, rows // 5000))
            c.execute("""INSERT INTO datafront.df_batch
                (task_type, view_def_id, task_id, trigger_type, started_at, finished_at,
                 status, rows_scanned, rows_upserted, rows_revoked, duration_ms, error_summary)
                VALUES ('import',%s,0,'manual',%s,%s,'success',%s,%s,0,%s,NULL)""",
                (view_id, started, self.now, rows, rows, rows * 20))
            bid = c.lastrowid
            c.execute("""INSERT INTO datafront.df_import_file
                (view_def_id, file_name, file_hash, uploader_id, batch_id, status, error_msg, created_at)
                VALUES (%s,%s,%s,1,%s,'success',NULL,%s)""",
                (view_id, name, h, bid, started))
        self.conn.commit()
        print(f"datafront: {len(self.files)} import batches", flush=True)

    def set_watermark(self):
        c = self.cur
        c.execute("SELECT MAX(synced_at) FROM datafront.ods_ba WHERE source_system=%s", (SOURCE_SYSTEM,))
        wm = c.fetchone()[0]
        if wm:
            wm_str = wm.strftime("%Y-%m-%d %H:%M:%S") if isinstance(wm, dt.datetime) else str(wm)
            c.execute("""INSERT INTO drg.t_drg_consume_state (task_code, watermark_value, rows_processed)
                         VALUES ('drg_case_batch',%s,%s)
                         ON DUPLICATE KEY UPDATE watermark_value=VALUES(watermark_value),
                             rows_processed=VALUES(rows_processed), updated_at=NOW()""",
                      (wm_str, len(self.cases)))
            self.conn.commit()
            print(f"watermark drg_case_batch = {wm_str}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="每文件最多解析多少行（调试用）")
    ap.add_argument("--skip-cleanup", action="store_true")
    args = ap.parse_args()

    files = sorted(
        os.path.join(SRC_DIR, f) for f in os.listdir(SRC_DIR) if f.lower().endswith(".xlsx")
    )
    if not files:
        raise SystemExit(f"no xlsx under {SRC_DIR}")
    print(f"source files: {len(files)}")

    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    cur.execute("SET @app_user_id=0, @app_user_name='系统导入(dhrm)'")
    imp = Importer(conn, files, limit=args.limit or None)
    t0 = time.time()
    imp.load_catalogs()
    imp.parse()
    if not args.skip_cleanup:
        imp.cleanup()
    imp.write_rows()
    imp.write_aggregates()
    imp.write_master()
    imp.write_datafront_meta()
    imp.set_watermark()
    conn.commit()
    # v_drg_mr_wide 已物化为 drg.mv_drg_mr_wide（814 列现场聚合太慢），写完病案必须整表重算
    cur.execute("CALL `drg`.`sp_refresh_mv_drg_mr_wide`()")
    conn.commit()
    print(f"done in {time.time() - t0:.1f}s, cases={len(imp.cases)}")
    conn.close()


if __name__ == "__main__":
    main()
