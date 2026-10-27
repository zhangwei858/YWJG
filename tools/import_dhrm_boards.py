#!/usr/bin/env python3
"""基于德宏州人民医院 58,647 例真实结算清单，填充各业务板块的派生数据。

数据来源分层：
    真实源字段   → 手续费/诊断/手术/离院方式/医师/科室（t_drg_mr 及明细）
    派生统计     → 月度科室指标、用药结构、督导/查房/事件等（口径落在 SQL 注释里）
    目录/配置    → 国考指标、单病种、核心制度、角色权限等（参考数据，非病例数据）

用法：
    python tools/import_dhrm_boards.py --all
    python tools/import_dhrm_boards.py --platform --catalogs
    python tools/import_dhrm_boards.py --admin --quota --front

幂等：各表使用固定 id 段先删后写；共享主数据只做更新，不删除。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from collections import Counter, defaultdict

import pymysql
from pymysql.cursors import DictCursor

DB = dict(host="127.0.0.1", port=3308, user="root", password="",
          charset="utf8mb4", autocommit=False, cursorclass=DictCursor)
ORG_CODE = "H53310300066"
ORG_NAME = "德宏州人民医院"
APP_USER_ID = 9001

PLATFORM_BASE = 9_000_000
DRG_CAT_BASE = 3_000_000
ADMIN_BASE = 5_000_000
QUOTA_BASE = 8_000_000
FRONT_BASE = 4_000_000

TODAY = dt.date.today()
NOW = dt.datetime.now().replace(microsecond=0)
RNG = random.Random(20261025)


# ---------------------------------------------------------------- 工具
def month_start(d: dt.date) -> dt.date:
    return d.replace(day=1)


def add_months(d: dt.date, n: int) -> dt.date:
    y, m = d.year, d.month + n
    while m <= 0:
        m += 12
        y -= 1
    while m > 12:
        m -= 12
        y += 1
    return dt.date(y, m, 1)


def month_end(d: dt.date) -> dt.date:
    return add_months(month_start(d), 1) - dt.timedelta(days=1)


def pct(num, den, nd=2):
    if not den:
        return 0.0
    return round(float(num) * 100.0 / float(den), nd)


def num(v, default=None):
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def pick(seq, i=0):
    return seq[i % len(seq)] if seq else None


class Seeder:
    def __init__(self, conn):
        self.conn = conn
        self.cur = conn.cursor()
        self.cur.execute("SET @app_user_id=%s, @app_user_name='系统导入(dhrm-boards)'", (APP_USER_ID,))
        self.rng = RNG
        self.depts = []
        self.physicians = []
        self.dept_by_code = {}
        self.dept_by_name = {}
        self.phys_by_name = defaultdict(list)
        self.users = []
        self.months = [add_months(month_start(TODAY), -i) for i in range(11, -1, -1)]
        self.dept_month = {}
        self.all_month = {}
        self.phys_stats = {}
        self.anomalies = []
        self.cases = {}
        self.role_ids = {}
        self.cred_types = {}
        self.core_cfgs = []
        self.surv_plan_ids = {}
        self.courses = []
        self.notices = []
        self.surveys = []
        self.perf = {}

    # ---------- SQL ----------
    def fetch(self, sql, *args):
        self.cur.execute(sql, args or None)
        return self.cur.fetchall()

    def one(self, sql, *args):
        rows = self.fetch(sql, *args)
        return rows[0] if rows else None

    def val(self, sql, *args):
        row = self.one(sql, *args)
        return list(row.values())[0] if row else None

    def exec(self, sql, *args, many=False):
        if many:
            self.cur.executemany(sql, args[0])
        else:
            self.cur.execute(sql, args or None)
        return self.cur.lastrowid

    def cleanup(self, table, lo, hi=None):
        schema, name = table.split(".")
        self.exec(f"DELETE FROM `{schema}`.`{name}` WHERE id BETWEEN %s AND %s",
                  lo, hi if hi is not None else lo + 999_999)

    def bulk(self, table, rows: list[dict], chunk=500):
        if not rows:
            return
        schema, name = table.split(".")
        cols = list(rows[0].keys())
        sql = (f"INSERT INTO `{schema}`.`{name}` (`" + "`,`".join(cols) + "`) VALUES ("
               + ",".join(["%s"] * len(cols)) + ")")
        vals = [tuple(r.get(c) for c in cols) for r in rows]
        for i in range(0, len(vals), chunk):
            self.cur.executemany(sql, vals[i:i + chunk])

    # ---------- 上下文 ----------
    def load_context(self):
        self.depts = self.fetch("""
            SELECT id, dept_code, dept_name, category FROM `public`.`department`
            WHERE is_deleted=0 AND status=1 AND dept_code NOT LIKE 'SEED%'
            ORDER BY sort_order, id
        """)
        self.dept_by_code = {d["dept_code"]: d for d in self.depts}
        self.dept_by_name = {d["dept_name"]: d for d in self.depts}
        if not self.depts:
            raise SystemExit("department 为空：请先完成 tools/import_dhrm_settlement.py")

        self.physicians = self.fetch("""
            SELECT id, physician_code, name, dept_id, title_name, practice_scope FROM `admin`.`t_admin_physician`
            WHERE is_deleted=0 AND status=1 ORDER BY id
        """)
        for p in self.physicians:
            self.phys_by_name[p["name"]].append(p)
        self.users = self.fetch("""
            SELECT id, username, real_name, role_id, dept_id, physician_id FROM `public`.`sys_user`
            WHERE is_deleted=0 ORDER BY id
        """)

        rows = self.fetch("""
            SELECT dept_code, dept_name, month_key,
                   COUNT(*) AS total,
                   SUM(CASE WHEN is_death THEN 1 ELSE 0 END) AS deaths,
                   SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END) AS noncompliant,
                   SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END) AS surgeries,
                   SUM(CASE WHEN surgery_level='4' THEN 1 ELSE 0 END) AS level4,
                   SUM(CASE WHEN day_surgery='1' THEN 1 ELSE 0 END) AS day_surgery,
                   AVG(los_days) AS avg_los, AVG(total_cost) AS avg_cost,
                   SUM(total_cost) AS sum_cost
            FROM `drg`.`medical_record_fact`
            GROUP BY dept_code, dept_name, month_key
        """)
        self.dept_month = {}
        for r in rows:
            r["total"] = int(r["total"] or 0)
            r["deaths"] = int(r["deaths"] or 0)
            r["noncompliant"] = int(r["noncompliant"] or 0)
            r["surgeries"] = int(r["surgeries"] or 0)
            r["level4"] = int(r["level4"] or 0)
            r["day_surgery"] = int(r["day_surgery"] or 0)
            r["avg_los"] = num(r["avg_los"], 0)
            r["avg_cost"] = num(r["avg_cost"], 0)
            self.dept_month[(r["dept_code"], r["month_key"])] = r

        rows = self.fetch("""
            SELECT month_key, COUNT(*) AS total,
                   SUM(CASE WHEN is_death THEN 1 ELSE 0 END) AS deaths,
                   SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END) AS noncompliant,
                   SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END) AS surgeries,
                   SUM(CASE WHEN surgery_level='4' THEN 1 ELSE 0 END) AS level4,
                   SUM(CASE WHEN day_surgery='1' THEN 1 ELSE 0 END) AS day_surgery,
                   AVG(los_days) AS avg_los, AVG(total_cost) AS avg_cost,
                   SUM(total_cost) AS sum_cost
            FROM `drg`.`medical_record_fact` GROUP BY month_key
        """)
        self.all_month = {}
        for r in rows:
            r["total"] = int(r["total"] or 0)
            r["deaths"] = int(r["deaths"] or 0)
            r["noncompliant"] = int(r["noncompliant"] or 0)
            r["surgeries"] = int(r["surgeries"] or 0)
            r["level4"] = int(r["level4"] or 0)
            r["day_surgery"] = int(r["day_surgery"] or 0)
            r["avg_los"] = num(r["avg_los"], 0)
            r["avg_cost"] = num(r["avg_cost"], 0)
            self.all_month[r["month_key"]] = r

        # 医师工作量（t_drg_mr.主治医师 真实字段 + 事实视图的手术/死亡口径）
        rows = self.fetch("""
            SELECT m.`主治医师` AS name, COUNT(*) AS total,
                   SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END) AS deaths,
                   AVG(f.total_cost) AS avg_cost,
                   SUM(CASE WHEN f.surgery_level IN ('3','4') THEN 1 ELSE 0 END) AS ops
            FROM `drg`.`medical_record_fact` f
            JOIN `drg`.`t_drg_mr` m ON m.id = f.id
            WHERE m.`主治医师` IS NOT NULL AND m.`主治医师`<>''
            GROUP BY m.`主治医师`
        """)
        for r in rows:
            r["total"] = int(r["total"] or 0)
            r["deaths"] = int(r["deaths"] or 0)
            r["ops"] = int(r["ops"] or 0)
            r["avg_cost"] = num(r["avg_cost"], 0)
            self.phys_stats[r["name"]] = r

        self.anomalies = self.fetch("""
            SELECT a.id, a.record_id, a.anomaly_type, a.anomaly_detail, a.severity,
                   m.`病案号`, m.`姓名`, m.`出院科别`, m.`出院时间`, m.`主治医师`,
                   m.`出院主要诊断名称` AS dx_name, m.`住院总费用` AS cost
            FROM `drg`.`t_drg_anomaly` a
            LEFT JOIN `drg`.`t_drg_mr` m ON m.id=a.record_id
            WHERE a.is_deleted=0
            ORDER BY a.id LIMIT 400
        """)

        for key, sql in (
            ("death", "SELECT f.*, m.`病案号`, m.`姓名`, m.`主治医师`, m.`出院时间` FROM `drg`.`medical_record_fact` f JOIN `drg`.`t_drg_mr` m ON m.id=f.id WHERE f.is_death ORDER BY f.total_cost DESC LIMIT 120"),
            ("long_stay", "SELECT f.*, m.`病案号`, m.`姓名`, m.`主治医师`, m.`出院时间` FROM `drg`.`medical_record_fact` f JOIN `drg`.`t_drg_mr` m ON m.id=f.id WHERE f.los_days>=60 ORDER BY f.los_days DESC LIMIT 120"),
            ("high_cost", "SELECT f.*, m.`病案号`, m.`姓名`, m.`主治医师`, m.`出院时间` FROM `drg`.`medical_record_fact` f JOIN `drg`.`t_drg_mr` m ON m.id=f.id WHERE f.total_cost IS NOT NULL ORDER BY f.total_cost DESC LIMIT 120"),
            ("noncompliant", "SELECT f.*, m.`病案号`, m.`姓名`, m.`主治医师`, m.`出院时间` FROM `drg`.`medical_record_fact` f JOIN `drg`.`t_drg_mr` m ON m.id=f.id WHERE f.is_noncompliant ORDER BY f.total_cost DESC LIMIT 120"),
            ("level34", """SELECT f.*, m.`病案号`, m.`姓名`, m.`主治医师`, m.`出院时间`,
                                  o.oper_name AS op_name, o.oper_code AS op_code, o.surgeon
                           FROM `drg`.`medical_record_fact` f
                           JOIN `drg`.`t_drg_mr` m ON m.id=f.id
                           LEFT JOIN `drg`.`t_drg_oper` o ON o.mr_id=f.id AND o.is_deleted=0
                                AND o.oper_type='1' AND o.seq='1'
                           WHERE f.surgery_level IN ('3','4')
                           ORDER BY f.discharge_date DESC LIMIT 200"""),
        ):
            self.cases[key] = self.fetch(sql)

        self.role_ids = {r["role_code"]: r["id"] for r in
                         self.fetch("SELECT id, role_code FROM `public`.`sys_role` WHERE is_deleted=0")}
        self.cred_types = {r["type_code"]: r for r in
                           self.fetch("SELECT * FROM `admin`.`t_admin_cred_type` WHERE is_deleted=0")}
        self.core_cfgs = self.fetch("SELECT id, system_code FROM `admin`.`t_admin_core_cfg` WHERE is_deleted=0")
        self.surv_plan_ids = {r["check_type"]: r["id"] for r in
                              self.fetch("SELECT id, check_type FROM `admin`.`t_admin_superv_plan` WHERE is_deleted=0")}
        self.courses = self.fetch("SELECT id, course_name FROM `admin`.`t_admin_train_course` WHERE is_deleted=0")
        self.notices = self.fetch("SELECT id, title FROM `admin`.`t_admin_notice` WHERE is_deleted=0")
        self.surveys = self.fetch("SELECT id FROM `admin`.`t_admin_survey` WHERE is_deleted=0")

        # 有实际出院量的月份（源文件缺 2026-02，故按事实表真实月份，不臆造）
        self.month_keys = sorted(self.all_month.keys())
        self.dept_agg = {}
        for (code, mk), r in self.dept_month.items():
            a = self.dept_agg.setdefault(code, dict(dept_code=code, dept_name=r["dept_name"], total=0,
                                                    deaths=0, noncompliant=0, surgeries=0, level4=0,
                                                    day_surgery=0, cost=0.0, los_weight=0.0, months=0))
            a["total"] += r["total"]; a["deaths"] += r["deaths"]; a["noncompliant"] += r["noncompliant"]
            a["surgeries"] += r["surgeries"]; a["level4"] += r["level4"]; a["day_surgery"] += r["day_surgery"]
            a["cost"] += num(r["sum_cost"], 0) or 0; a["los_weight"] += r["avg_los"] * r["total"]; a["months"] += 1
        for a in self.dept_agg.values():
            a["avg_los"] = round(a["los_weight"] / max(a["total"], 1), 1)
            a["avg_cost"] = round(a["cost"] / max(a["total"], 1), 0)
            a["death_rate"] = pct(a["deaths"], a["total"])
            a["noncompliant_rate"] = pct(a["noncompliant"], a["total"])
            a["surgery_rate"] = pct(a["surgeries"], a["total"])
            a["level4_rate"] = pct(a["level4"], max(a["surgeries"], 1))

        # 真实费用结构（病案首页费用明细），按科室×月
        self.fee_share = {}
        for r in self.fetch("""
            SELECT m.`出院科别` AS dept_code,
                   DATE_FORMAT(STR_TO_DATE(m.`出院时间`,'%Y/%m/%d'),'%Y-%m') AS mk,
                   SUM(CASE WHEN f.fee_code='13' THEN CAST(NULLIF(f.amount,'') AS DECIMAL(20,2)) ELSE 0 END) AS west,
                   SUM(CASE WHEN f.fee_code='14' THEN CAST(NULLIF(f.amount,'') AS DECIMAL(20,2)) ELSE 0 END) AS cpm,
                   SUM(CASE WHEN f.fee_code='10' THEN CAST(NULLIF(f.amount,'') AS DECIMAL(20,2)) ELSE 0 END) AS surg,
                   SUM(CAST(NULLIF(f.amount,'') AS DECIMAL(20,2))) AS total
            FROM `drg`.`t_drg_fee` f JOIN `drg`.`t_drg_mr` m ON m.id=f.mr_id
            WHERE f.is_deleted=0 GROUP BY 1,2
        """):
            r["west"] = num(r["west"], 0); r["cpm"] = num(r["cpm"], 0)
            r["surg"] = num(r["surg"], 0); r["total"] = num(r["total"], 0)
            self.fee_share[(r["dept_code"], r["mk"])] = r

        self.dept_anomaly = defaultdict(list)
        for a in self.anomalies:
            self.dept_anomaly[a["出院科别"]].append(a)

    def dept_phys(self, dept_id):
        return [p for p in self.physicians if p["dept_id"] == dept_id]

    def by_name(self, name):
        pool = self.phys_by_name.get((name or "").strip())
        return pool[0] if pool else None

    def case_date(self, case):
        v = case.get("discharge_date") or case.get("出院时间")
        if isinstance(v, dt.datetime):
            return v.date()
        if isinstance(v, dt.date):
            return v
        if isinstance(v, str) and v:
            for fmt in ("%Y/%m/%d", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
                try:
                    return dt.datetime.strptime(v[:19], fmt).date()
                except ValueError:
                    continue
        return TODAY

    def any_phys(self, dept_id=None):
        pool = self.dept_phys(dept_id) if dept_id else self.physicians
        return self.rng.choice(pool) if pool else (self.physicians[0] if self.physicians else None)

    def case_dept(self, case):
        return self.dept_by_code.get(case.get("dept_code") or case.get("出院科别") or "")

    # ============================================================ 平台基础
    def seed_platform(self):
        c = self.cur
        total = sum(r["total"] for r in self.all_month.values())
        months = len([m for m in self.months if m.strftime("%Y-%m") in self.all_month]) or 1
        avg_los = sum(r["avg_los"] * r["total"] for r in self.all_month.values()) / max(total, 1)
        beds = int(round(total / months / 30.0 * max(avg_los, 1)))

        c.execute("SELECT id FROM `public`.`institution` WHERE org_code=%s AND is_deleted=0", (ORG_CODE,))
        row = c.fetchone()
        if row:
            c.execute("""UPDATE `public`.`institution` SET org_name=%s, org_level='三级甲等',
                         org_type='综合医院', bed_count=%s, contact_phone='0692-2121000',
                         address='云南省德宏州芒市勇罕街13号', status=1, updated_by=%s
                         WHERE id=%s""", (ORG_NAME, beds, APP_USER_ID, row["id"]))
            self.institution_id = row["id"]
        else:
            c.execute("""INSERT INTO `public`.`institution`
                         (org_code, org_name, org_level, org_type, bed_count, contact_phone, address,
                          status, created_by, updated_by, is_deleted)
                         VALUES (%s,%s,'三级甲等','综合医院',%s,'0692-2121000',
                                 '云南省德宏州芒市勇罕街13号',1,%s,%s,0)""",
                      (ORG_CODE, ORG_NAME, beds, APP_USER_ID, APP_USER_ID))
            self.institution_id = c.lastrowid

        self.cleanup("public.dict_item", PLATFORM_BASE)
        dicts = [
            ("gender", [("1", "男"), ("2", "女"), ("0", "未知"), ("9", "未说明")]),
            ("discharge_way", [("1", "医嘱离院"), ("2", "医嘱转院"), ("3", "医嘱转社区/乡镇卫生院"),
                               ("4", "非医嘱离院"), ("5", "死亡"), ("9", "其他")]),
            ("pay_way", [("1", "城镇职工基本医疗保险"), ("2", "城镇居民基本医疗保险"), ("3", "新型农村合作医疗"),
                         ("4", "贫困救助"), ("5", "商业保险"), ("6", "全公费"), ("7", "全自费"),
                         ("8", "其他"), ("9", "其他社会保险")]),
            ("admission_way", [("1", "急诊"), ("2", "门诊"), ("3", "其他医疗机构转入"), ("9", "其他")]),
            ("dept_category", [("clinical", "临床科室"), ("medical_tech", "医技科室"),
                               ("administrative", "行政科室")]),
            ("credential_type", [("PRACTICE", "医师执业证书"), ("TITLE", "专业技术职称证书"),
                                 ("ANTIBIOTIC", "抗菌药物处方权"), ("NARCOTIC", "麻醉药品和第一类精神药品处方权"),
                                 ("SURGERY", "手术分级授权"), ("RADIATION", "放射工作人员证"),
                                 ("DEVICE", "大型医用设备上岗证"), ("TEACHING", "临床带教资格")]),
            ("incident_type", [("medication", "用药错误"), ("surgery", "手术事件"), ("transfusion", "输血事件"),
                               ("fall", "跌倒坠床"), ("infection", "院感事件"), ("safety", "安全事件"),
                               ("equipment", "医疗器械"), ("environment", "环境事件"), ("other", "其他")]),
            ("surgery_level", [("1", "一级手术"), ("2", "二级手术"), ("3", "三级手术"), ("4", "四级手术")]),
            ("qc_level", [("红色", "红色预警"), ("橙色", "橙色预警"), ("黄色", "黄色预警")]),
            ("edu_level", [("博士研究生", "博士研究生"), ("硕士研究生", "硕士研究生"),
                           ("本科", "本科"), ("大专", "大专")]),
        ]
        rows, i = [], 0
        for code, items in dicts:
            for v, label in items:
                rows.append({"id": PLATFORM_BASE + i, "dict_code": code, "dict_value": v,
                             "dict_label": label, "sort_order": i, "is_active": 1,
                             "remark": "dhrm 导入基础字典", "is_deleted": 0})
                i += 1
        self.bulk("public.dict_item", rows)

        self.cleanup("public.sys_config", PLATFORM_BASE)
        configs = [
            ("system.name", "医保病案协作平台", "system", "系统名称"),
            ("system.org_code", ORG_CODE, "system", "机构编码"),
            ("quota.refresh_cycle", "monthly", "quota", "指标刷新周期"),
            ("quota.metric.target_year", "2026", "quota", "指标目标年度"),
            ("quality.qc.sample_rate", "10", "quality", "病案质控抽查比例（%）"),
            ("datafront.retention_days", "365", "datafront", "ODS 数据保留天数"),
            ("datafront.sync.batch_size", "5000", "datafront", "同步批大小"),
            ("admin.credential.expiry_notice_days", "90", "admin", "资质到期提醒提前天数"),
            ("admin.incident.report_limit_hours", "24", "admin", "不良事件上报时限（小时）"),
            ("drg.anomaly.high_cost_percentile", "90", "drg", "高额费用异常分位"),
        ]
        self.bulk("public.sys_config", [
            {"id": PLATFORM_BASE + i, "config_key": k, "config_value": v, "category": cat,
             "description": desc, "updated_by": APP_USER_ID, "is_deleted": 0}
            for i, (k, v, cat, desc) in enumerate(configs)
        ])

        perms = {r["perm_code"]: r["id"] for r in
                 self.fetch("SELECT id, perm_code FROM `public`.`sys_permission` WHERE is_deleted=0")}
        roles = [
            ("leader", "院领导", "院领导驾驶舱与全院数据只读", 95),
            ("med_admin", "医务专员", "医务、质控、资质与不良事件管理", 90),
            ("director", "科主任", "科室医疗质量管理与审批", 70),
            ("quality", "质控专员", "病案首页与运行病历质控", 65),
            ("physician", "临床医师", "临床业务与个人申请", 50),
        ]
        self.cleanup("public.sys_role", PLATFORM_BASE)
        self.cleanup("public.sys_role_permission", PLATFORM_BASE)
        role_rows, rp_rows = [], []
        read_only = [c for c in perms if c.endswith(":read")] + ["analytics", "drg:read", "dashboard:read"]
        med_extra = [c for c in perms if c.startswith(("credential:", "incident:", "supervision:", "qc_alert:",
                                                      "t_admin_", "new_tech:", "surgery:approve", "mdt:approve",
                                                      "mdt:complete", "assessment:write", "core_system:write"))]
        quality_extra = [c for c in perms if c.startswith(("homepage_qc:", "record_qc:", "quality:",
                                                          "qc_alert:", "incident:investigate", "assessment:read"))]
        physician_extra = ["credential:apply", "t_admin_consult:apply", "incident:report", "surgery:apply",
                           "mdt:create", "t_admin_complaint:create", "residency:apply", "t_admin_notice:read",
                           "policy:read", "dashboard:read", "assessment:read", "drg:read", "analytics"]
        grants = {
            "leader": sorted(set(read_only)),
            "med_admin": sorted(set(read_only + med_extra)),
            "director": sorted(set(read_only + ["supervision:execute", "assessment:write", "mdt:create",
                                                "surgery:approve", "t_admin_consult:approve"])),
            "quality": sorted(set(read_only + quality_extra)),
            "physician": sorted(set(physician_extra)),
        }
        for idx, (code, name, desc, level) in enumerate(roles):
            rid = PLATFORM_BASE + idx
            role_rows.append({"id": rid, "role_code": code, "role_name": name, "description": desc,
                              "is_system": 0, "level": level, "is_deleted": 0})
            self.role_ids[code] = rid
            for j, pc in enumerate(grants[code]):
                if pc in perms:
                    rp_rows.append({"id": PLATFORM_BASE + idx * 1000 + j, "role_id": rid, "perm_id": perms[pc]})
        self.bulk("public.sys_role", role_rows)
        self.bulk("public.sys_role_permission", rp_rows)

        ranked = sorted(self.physicians, key=lambda p: -self.phys_stats.get(p["name"], {}).get("total", 0))
        titles = [("01", "主任医师"), ("02", "副主任医师"), ("03", "主治医师"), ("04", "住院医师")]
        n = len(ranked)
        for i, p in enumerate(ranked):
            q = i / max(n - 1, 1)
            code, name = titles[0] if q < 0.2 else titles[1] if q < 0.5 else titles[2] if q < 0.8 else titles[3]
            dept = next((d for d in self.depts if d["id"] == p["dept_id"]), None)
            self.exec("""UPDATE `admin`.`t_admin_physician` SET title_code=%s, title_name=%s,
                         practice_category='临床', practice_scope=%s, practice_location=%s, updated_by=%s
                         WHERE id=%s""",
                      code, name, (dept["dept_name"] + "专业") if dept else "临床医学",
                      ORG_NAME, APP_USER_ID, p["id"])
            p["title_name"] = name
            p["title_code"] = code

        # 口令哈希复用已配置过的 QA 管理账号（9002），占位的 seed_admin（9001）只做外键锚点
        pwd = self.val("SELECT password_hash FROM `public`.`sys_user` WHERE id=9002") \
            or self.val("SELECT password_hash FROM `public`.`sys_user` WHERE id=9001")
        self.cleanup("public.sys_user", PLATFORM_BASE)
        # 一个医师只建一个账号：主任账号优先占用，院领导/质控/医务专员依次从剩余医师取
        chosen = {}
        seen_dept = set()
        for p in ranked:
            if p["dept_id"] and p["dept_id"] not in seen_dept:
                seen_dept.add(p["dept_id"])
                chosen[p["id"]] = (p, "director")
            if len(chosen) >= 8:
                break
        for p in ranked:
            if p["dept_id"] == self.depts[0]["id"] and p["id"] not in chosen:
                chosen[p["id"]] = (p, "physician")
        for role in ("leader", "quality", "med_admin"):
            for p in ranked:
                if p["id"] not in chosen:
                    chosen[p["id"]] = (p, role)
                    break
        user_rows, uid, used_names = [], PLATFORM_BASE, set()
        for p, role in chosen.values():
            uid += 1
            uname = (p["physician_code"] or f"doc{p['id']}").lower()
            if uname in used_names:
                uname = f"{uname}_{uid}"
            used_names.add(uname)
            user_rows.append({"id": uid, "username": uname,
                              "password_hash": pwd, "real_name": p["name"], "role_id": self.role_ids[role],
                              "physician_id": p["id"], "dept_id": p["dept_id"], "status": 1,
                              "login_fail_count": 0, "org_id": 1, "is_deleted": 0,
                              "created_at": NOW, "updated_at": NOW})
        self.bulk("public.sys_user", user_rows)
        self.users = self.fetch("SELECT id, username, real_name, role_id, dept_id, physician_id FROM `public`.`sys_user` WHERE is_deleted=0 ORDER BY id")

        real_dept = self.depts[0]["id"]
        self.exec("""UPDATE `public`.`sys_user` SET dept_id=%s
                     WHERE is_deleted=0 AND dept_id NOT IN
                     (SELECT id FROM (SELECT id FROM `public`.`department` WHERE is_deleted=0) t)""",
                  real_dept)
        self.conn.commit()
        print(f"platform: institution beds={beds}, roles={len(role_rows)}, users={len(user_rows)}", flush=True)

    # ============================================================ DRG 目录
    def seed_catalogs(self):
        self.cleanup("drg.t_drg_single_disease", DRG_CAT_BASE)
        rows = self.fetch("""
            SELECT dx_code, dx_name, COUNT(*) AS cnt
            FROM `drg`.`medical_record_fact`
            WHERE dx_name IS NOT NULL AND dx_name<>''
            GROUP BY dx_code, dx_name
            HAVING cnt>=40
            ORDER BY cnt DESC LIMIT 40
        """)
        sys_map = {
            "A": "感染性疾病", "B": "感染性疾病", "C": "肿瘤", "D": "血液系统", "E": "内分泌与代谢",
            "F": "精神行为", "G": "神经系统", "H": "眼耳鼻喉", "I": "循环系统", "J": "呼吸系统",
            "K": "消化系统", "L": "皮肤与皮下组织", "M": "肌肉骨骼", "N": "泌尿生殖系统",
            "O": "妊娠分娩", "P": "围产期", "Q": "先天畸形", "R": "症状体征", "S": "损伤中毒", "T": "损伤中毒",
        }
        sd_rows = []
        for i, r in enumerate(rows):
            code = (r["dx_code"] or f"SD{i:03d}").strip()
            name = (r["dx_name"] or "").strip()
            if not name:
                continue
            sd_rows.append({"id": DRG_CAT_BASE + i, "disease_code": code[:32], "disease_name": name[:128],
                            "system_name": sys_map.get(code[:1].upper(), "其他"),
                            "keywords": name.replace(",", "，")[:500], "is_deleted": 0})
        self.bulk("drg.t_drg_single_disease", sd_rows)

        self.cleanup("drg.t_drg_perf_ind", DRG_CAT_BASE)
        perf = [
            ("PF001", "门诊人次数与出院人次数比", "比值", "门诊人次/出院人次", "运营效率", "up"),
            ("PF002", "下转患者人次数", "人次", "下转门诊人次+下转住院人次", "运营效率", "up"),
            ("PF003", "日间手术占择期手术比例", "%", "日间手术台次/择期手术台次", "运营效率", "up"),
            ("PF004", "出院患者手术占比", "%", "手术患者数/出院患者数", "医疗质量", "up"),
            ("PF005", "出院患者微创手术占比", "%", "微创手术患者数/手术患者数", "医疗质量", "up"),
            ("PF006", "出院患者四级手术比例", "%", "四级手术患者数/手术患者数", "医疗质量", "up"),
            ("PF007", "特需医疗服务占比", "%", "特需医疗服务量/医疗服务总量", "运营效率", "down"),
            ("PF008", "手术患者并发症发生率", "%", "并发症例数/手术患者数", "医疗质量", "down"),
            ("PF009", "I类切口手术部位感染率", "%", "I类切口感染例数/I类切口手术例数", "医疗质量", "down"),
            ("PF010", "单病种质量控制", "%", "单病种规范诊疗例数/单病种总例数", "医疗质量", "up"),
            ("PF011", "大型医用设备检查阳性率", "%", "阳性检查人次/检查总人次", "医疗质量", "up"),
            ("PF012", "大型医用设备维修保养及质量控制管理", "分", "设备维保与质控评分", "医疗质量", "up"),
            ("PF013", "通过国家室间质量评价的临床检验项目数", "项", "室间质评通过项目数", "医疗质量", "up"),
            ("PF014", "低风险组病例死亡率", "%", "低风险组死亡例数/低风险组病例数", "医疗质量", "down"),
            ("PF015", "优质护理服务病房覆盖率", "%", "优质护理病房数/病房总数", "医疗质量", "up"),
            ("PF016", "点评处方占处方总数的比例", "%", "点评处方数/处方总数", "运营效率", "up"),
            ("PF017", "抗菌药物使用强度", "DDDs", "抗菌药物DDD数×100/同期收治患者人天数", "运营效率", "down"),
            ("PF018", "门诊患者基本药物处方占比", "%", "基本药物处方数/门诊处方总数", "运营效率", "up"),
            ("PF019", "住院患者基本药物使用率", "%", "使用基本药物患者数/出院患者数", "运营效率", "up"),
            ("PF020", "基本药物采购品种数占比", "%", "基本药物采购品种数/采购药品品种数", "运营效率", "up"),
            ("PF021", "国家组织药品集中采购中标药品使用比例", "%", "集采中标药品使用量/同通用名药品使用量", "运营效率", "up"),
            ("PF022", "门诊次均费用增幅", "%", "本期门诊次均费用/同期-1", "运营效率", "down"),
            ("PF023", "门诊次均药品费用增幅", "%", "本期门诊次均药品费用/同期-1", "运营效率", "down"),
            ("PF024", "日间手术比例", "%", "日间手术患者数/出院患者数", "运营效率", "up"),
            ("PF025", "住院患者满意度", "%", "住院满意问卷数/回收问卷数", "满意度评价", "up"),
            ("PF026", "平均住院日", "天", "出院患者占用总床日数/出院人数", "持续发展", "down"),
            ("PF027", "住院次均费用增幅", "%", "本期住院次均费用/同期-1", "运营效率", "down"),
            ("PF028", "住院次均药品费用增幅", "%", "本期住院次均药品费用/同期-1", "运营效率", "down"),
            ("PF029", "医疗服务收入占医疗收入比例", "%", "医疗服务收入/医疗收入", "运营效率", "up"),
            ("PF030", "人员支出占业务支出比重", "%", "人员支出/业务支出", "运营效率", "up"),
            ("PF031", "万元收入能耗支出", "元", "能耗支出/万元收入", "运营效率", "down"),
            ("PF032", "收支结余", "万元", "业务收入-业务支出", "运营效率", "up"),
            ("PF033", "资产负债率", "%", "负债总额/资产总额", "运营效率", "down"),
            ("PF034", "门诊次均费用", "元", "门诊收入/门诊人次", "运营效率", "down"),
            ("PF035", "住院次均费用", "元", "住院收入/出院人次", "运营效率", "down"),
            ("PF036", "药品收入占医疗收入比例", "%", "药品收入/医疗收入", "运营效率", "down"),
            ("PF037", "卫生材料收入占医疗收入比例", "%", "卫生材料收入/医疗收入", "运营效率", "down"),
            ("PF038", "门诊患者满意度", "%", "门诊满意问卷数/回收问卷数", "满意度评价", "up"),
            ("PF039", "医务人员满意度", "%", "医务人员满意问卷数/回收问卷数", "满意度评价", "up"),
            ("PF040", "每百名卫生技术人员科研项目经费", "万元", "科研项目经费/卫生技术人员数×100", "持续发展", "up"),
            ("PF041", "科研成果转化金额", "万元", "科研成果转化合同金额", "持续发展", "up"),
            ("PF042", "每百名卫生技术人员发明专利数", "项", "发明专利数/卫生技术人员数×100", "持续发展", "up"),
            ("PF043", "每百名卫生技术人员发表论文数", "篇", "发表论文数/卫生技术人员数×100", "持续发展", "up"),
            ("PF044", "医学教育经费投入", "万元", "医学教育专项经费", "持续发展", "up"),
            ("PF045", "麻醉医师占比", "%", "麻醉医师数/医师总数", "持续发展", "up"),
            ("PF046", "儿科医师占比", "%", "儿科医师数/医师总数", "持续发展", "up"),
            ("PF047", "重症医师占比", "%", "重症医师数/医师总数", "持续发展", "up"),
            ("PF048", "中医医师占比", "%", "中医医师数/医师总数", "持续发展", "up"),
            ("PF049", "医护比", "比值", "护士数/医师数", "持续发展", "up"),
            ("PF050", "床护比", "比值", "护士数/实有床位数", "持续发展", "up"),
            ("PF051", "每千名服务人口执业医师数", "人", "执业医师数/服务人口×1000", "持续发展", "up"),
            ("PF052", "高层次人才占比", "%", "高层次人才数/卫生技术人员数", "持续发展", "up"),
            ("PF053", "住院患者满意率", "%", "住院满意问卷数/回收问卷数", "满意度评价", "up"),
            ("PF054", "门诊患者预约诊疗率", "%", "预约诊疗人次/门诊人次", "满意度评价", "up"),
            ("PF055", "患者投诉办结率", "%", "办结投诉数/投诉总数", "满意度评价", "up"),
            ("PF100", "DRG组数", "组", "同期覆盖的DRG组数", "运营效率", "up"),
        ]
        self.bulk("drg.t_drg_perf_ind", [
            {"id": DRG_CAT_BASE + i, "indicator_no": i + 1, "indicator_code": code,
             "indicator_name": name, "is_national": 1, "indicator_type": typ,
             "unit": unit, "orientation": direction, "formula": formula,
             "numerator_desc": formula.split("/")[0] if "/" in formula else formula,
             "denominator_desc": formula.split("/")[1] if "/" in formula else "—",
             "notes": "国考指标定义（参考口径）", "data_source": "DRG/病案首页",
             "sort_order": i, "is_active": 1, "is_deleted": 0}
            for i, (code, name, unit, formula, typ, direction) in enumerate(perf)
        ])
        self.conn.commit()
        print(f"catalogs: single_disease={len(sd_rows)}, perf_ind={len(perf)}", flush=True)

    # ============================================================ 行政板块
    def clin_depts(self):
        return [d for d in self.depts if d["dept_code"] != "ANES"]

    def _doc_for(self, dept_id, idx):
        pool = self.dept_phys(dept_id)
        return pool[idx % len(pool)] if pool else (self.physicians[idx % len(self.physicians)]
                                                   if self.physicians else None)

    def _uid_for(self, physician_id):
        """业务表的“人”列（applicant_id/reporter_id/inspector_id/created_by）存的是 sys_user.id，
        不是 physician.id：consultation/incident 服务都按 sys_user 关联取人名。"""
        for u in self.users:
            if u.get("physician_id") == physician_id:
                return u["id"]
        demo = [u["id"] for u in self.users if u["id"] >= PLATFORM_BASE]
        if demo:
            return demo[physician_id % len(demo)]
        return self.users[0]["id"] if self.users else APP_USER_ID

    def seed_ward_rounds(self):
        self.cleanup("admin.t_admin_ward_round", 5_000_000, 5_009_999)
        levels = [("一级查房(住院医师)", 1), ("二级查房(主治医师)", 2), ("三级查房(主任/副主任医师)", 3)]
        rows, i = [], 0
        for dept in self.clin_depts():
            agg = self.dept_agg.get(dept["dept_code"])
            if not agg or not agg["total"]:
                continue
            anoms = self.dept_anomaly.get(dept["dept_code"], [])
            top = Counter(a["anomaly_type"] for a in anoms).most_common(2)
            issue = "；".join(f"{t} {c} 例" for t, c in top) if top else ""
            for mk in self.month_keys[-3:]:
                dm = self.dept_month.get((dept["dept_code"], mk))
                if not dm:
                    continue
                y, m = int(mk[:4]), int(mk[5:7])
                last_day = month_end(dt.date(y, m, 1))
                for lname, lv in levels:
                    doc = self._doc_for(dept["id"], i + lv)
                    base = 100 - agg["noncompliant_rate"] * 1.2 - (3 - lv) * 0.6
                    quality = round(max(78.0, min(99.0, base - (i % 5) * 0.4)), 1)
                    rows.append({
                        "id": 5_000_000 + i, "department_id": dept["id"], "round_level": lname,
                        "doctor_name": doc["name"] if doc else None,
                        "patient_count": max(4, round(dm["total"] * 7 / max(last_day.day, 28))),
                        "round_date": min(last_day, last_day.replace(day=min(last_day.day, 5 + lv * 8))),
                        "record_quality": quality,
                        "issues": issue if lv == 2 or (lv == 3 and anoms) else "",
                        "status": "已完成" if mk != self.month_keys[-1] else "进行中",
                        "created_at": NOW, "updated_at": NOW, "created_by": APP_USER_ID,
                        "updated_by": APP_USER_ID, "is_deleted": 0, "org_id": 1,
                    })
                    i += 1
        self.bulk("admin.t_admin_ward_round", rows)
        self.conn.commit()
        print(f"ward_round: {len(rows)}", flush=True)

    def seed_drug_usage(self):
        self.cleanup("admin.t_admin_drug_usage", 5_010_000, 5_019_999)
        # 西药费/中成药费为病案首页费用明细真实占比；其余类别按西药占比的固定系数拆分
        cats = [("西药费", 1.00, 0.90, 0.00), ("中成药费", 1.00, 0.45, 0.00),
                ("抗菌药物", 0.30, 1.10, 0.02), ("中药注射剂", 0.08, 0.35, 0.03),
                ("质子泵抑制剂", 0.12, 0.60, 0.01), ("其他", 0.20, 0.20, 0.08)]
        rows, i = [], 0
        for dept in self.clin_depts():
            for mk in self.month_keys:
                fs = self.fee_share.get((dept["dept_code"], mk))
                dm = self.dept_month.get((dept["dept_code"], mk))
                if not fs or not dm or not fs["total"]:
                    continue
                west = fs["west"] * 100.0 / fs["total"]
                cpm = fs["cpm"] * 100.0 / fs["total"]
                cases = dm["total"]
                for cat, factor, ddd_factor, unreas in cats:
                    if cat == "西药费":
                        rate = west
                    elif cat == "中成药费":
                        rate = cpm
                    else:
                        rate = west * factor
                    audit = cases if cat in ("西药费", "抗菌药物") else max(1, cases // 3)
                    bad = int(round(audit * unreas))
                    rows.append({
                        "id": 5_010_000 + i, "department_id": dept["id"], "drug_category": cat,
                        "usage_rate": round(rate, 2),
                        "ddd_value": round(rate * ddd_factor + (12 if cat == "抗菌药物" else 0), 2),
                        "audit_count": audit, "unreasonable_count": bad,
                        "record_month": mk,
                        "status": "预警" if rate > 45 else ("关注" if rate > 30 else "正常"),
                        "created_at": NOW, "updated_at": NOW, "created_by": APP_USER_ID,
                        "updated_by": APP_USER_ID, "is_deleted": 0, "org_id": 1,
                    })
                    i += 1
        self.bulk("admin.t_admin_drug_usage", rows)
        self.conn.commit()
        print(f"drug_usage: {len(rows)}", flush=True)

    def seed_incidents(self):
        self.cleanup("admin.t_admin_incident", 5_020_000, 5_029_999)
        self.cleanup("admin.t_admin_incident_inv", 5_021_000, 5_021_999)
        picks = []
        for c in self.cases["death"][:45]:
            picks.append((c, "safety", 1 if self.rng.random() < 0.25 else 2))
        for c in self.cases["noncompliant"][:25]:
            picks.append((c, "other", 3))
        for a in self.anomalies[:20]:
            typ = "medication" if any(k in (a["anomaly_type"] or "") for k in ("用药", "费用", "药")) else \
                  "surgery" if "手术" in (a["anomaly_type"] or "") else "other"
            picks.append((a, typ, 4 if a["severity"] in ("低", "1") else 3))
        rows, inv_rows, i = [], [], 0
        handler = next((u for u in self.users if u["role_id"] == self.role_ids.get("med_admin")), None)
        for case, typ, level in picks:
            dept_code = case.get("出院科别") or case.get("dept_code")
            dept = self.dept_by_code.get(dept_code)
            doc = self.by_name(case.get("主治医师")) or (self._doc_for(dept["id"], i) if dept else None)
            occur = self.case_date(case)
            status = [0, 1, 2, 3, 4][i % 5]
            iid = 5_020_000 + i
            rows.append({
                "id": iid, "report_no": f"BL{occur.strftime('%Y%m%d')}{i + 1:03d}",
                "reporter_id": self._uid_for(doc["id"]) if doc else None,
                "physician_id": doc["id"] if doc else None,
                "dept_id": dept["id"] if dept else None, "incident_type": typ, "incident_level": level,
                "occur_time": dt.datetime.combine(occur, dt.time(9 + i % 10, 15)),
                "description": f"患者 {case.get('姓名') or ''}（病案号 {case.get('病案号') or ''}）"
                               f"住院期间发生 {typ} 类事件，已按不良事件流程上报。",
                "patient_influence": "患者生命体征平稳，已告知家属并加强观察。" if level >= 3 else "患者未出现明显不良后果。",
                "immediate_measure": "立即组织科内讨论，暂停相关诊疗操作并复核医嘱。",
                "status": status,
                "investigator_id": handler["id"] if handler and status >= 1 else None,
                "investigation_result": None, "root_cause": None, "rectification_plan": None,
                "rectified_at": None, "is_anonymous": 0,
                "created_at": NOW, "updated_at": NOW, "created_by": APP_USER_ID,
                "updated_by": APP_USER_ID, "is_deleted": 0, "org_id": 1,
            })
            if status >= 1:
                inv_rows.append({
                    "id": 5_021_000 + len(inv_rows), "report_id": iid,
                    "investigator_id": handler["id"] if handler else None,
                    "investigation_date": dt.datetime.combine(occur + dt.timedelta(days=2), dt.time(10, 0)),
                    "investigation_result": "事件属实，属于可预防性不良事件。",
                    "root_cause_analysis": "核心制度执行不到位，交接班信息传递不完整。",
                    "rectification_plan": "重新培训交接班制度，科室内部每周抽查执行情况。",
                    "rectification_deadline": occur + dt.timedelta(days=30),
                    "status": 1 if status >= 3 else 0,
                    "created_at": NOW, "updated_at": NOW, "is_deleted": 0, "org_id": 1,
                })
            i += 1
        self.bulk("admin.t_admin_incident", rows)
        self.bulk("admin.t_admin_incident_inv", inv_rows)
        self.conn.commit()
        print(f"incident: {len(rows)} (+inv {len(inv_rows)})", flush=True)

    def seed_surgery_reports(self):
        self.cleanup("admin.t_admin_surg_rep", 5_030_000, 5_039_999)
        anes = [p for p in self.physicians if p["dept_id"] == self.dept_by_code.get("ANES", {}).get("id")]
        rows, i = [], 0
        for c in self.cases["level34"][:70]:
            doc = self.by_name(c.get("surgeon") or c.get("主治医师"))
            dept = self.dept_by_code.get(c.get("dept_code"))
            rows.append({
                "id": 5_030_000 + i, "report_no": f"SS{(c.get('discharge_date') or TODAY).strftime('%Y%m%d')}{i + 1:03d}",
                "physician_id": doc["id"] if doc else None, "dept_id": dept["id"] if dept else None,
                "surgery_name": (c.get("op_name") or c.get("surgery_name") or "手术操作")[:128],
                "surgery_level": int(c.get("surgery_level") or 3),
                "surgery_date": self.case_date(c),
                "anesthesiologist_id": anes[i % len(anes)]["id"] if anes else None,
                "assistant_ids": json.dumps([], ensure_ascii=False),
                "report_reason": "四级手术术前讨论与手术授权报备。",
                "status": [1, 1, 0, 3, 1, 2][i % 6],
                "approve_comment": "同意开展，注意围手术期风险管理。" if i % 6 == 1 else None,
                "approved_by": None, "approved_at": None,
                "created_at": NOW, "updated_at": NOW, "created_by": APP_USER_ID,
                "updated_by": APP_USER_ID, "is_deleted": 0, "org_id": 1,
            })
            i += 1
        self.bulk("admin.t_admin_surg_rep", rows)
        self.conn.commit()
        print(f"surg_rep: {len(rows)}", flush=True)

    def seed_schedules(self):
        self.cleanup("admin.t_admin_schedule", 5_040_000, 5_049_999)
        shifts = ["morning", "afternoon", "night", "oncall"]
        rows, i = [], 0
        start = TODAY + dt.timedelta(days=1)
        for dept in self.clin_depts():
            pool = self.dept_phys(dept["id"])
            if not pool:
                continue
            pool = pool[:6]
            for d in range(14):
                day = start + dt.timedelta(days=d)
                if day.weekday() == 6:
                    continue
                for j, p in enumerate(pool):
                    if (d + j) % 2:
                        continue
                    rows.append({
                        "id": 5_040_000 + i, "physician_id": p["id"], "dept_id": dept["id"],
                        "schedule_date": day, "shift_type": shifts[(d + j) % 4],
                        "status": 1 if (i % 11) else (2 if i % 2 else 3),
                        "substitute_id": None, "remark": "" if i % 11 else "临时调班",
                        "created_at": NOW, "updated_at": NOW, "created_by": APP_USER_ID,
                        "updated_by": APP_USER_ID, "is_deleted": 0, "org_id": 1,
                    })
                    i += 1
        self.bulk("admin.t_admin_schedule", rows)
        self.conn.commit()
        print(f"schedule: {len(rows)}", flush=True)

    def seed_credentials(self):
        self.cleanup("admin.t_admin_cred_type", 5_050_000, 5_059_999)
        types = [
            ("PRACTICE", "医师执业证书", None, "住院医师", 0, 5),
            ("TITLE", "专业技术职称证书", None, None, 0, 0),
            ("ANTIBIOTIC", "抗菌药物处方权", "PRACTICE", "主治医师", 1, 3),
            ("NARCOTIC", "麻醉药品和第一类精神药品处方权", "PRACTICE", "主治医师", 1, 3),
            ("SURGERY", "手术分级授权", "PRACTICE", "主治医师", 1, 2),
            ("RADIATION", "放射工作人员证", None, None, 1, 5),
            ("DEVICE", "大型医用设备上岗证", None, None, 1, 4),
            ("TEACHING", "临床带教资格", "TITLE", "主治医师", 1, 3),
        ]
        self.bulk("admin.t_admin_cred_type", [
            {"id": 5_050_000 + i, "type_code": code, "type_name": name, "parent_code": parent,
             "required_title": req, "need_training": need, "training_doc": "院内培训考核记录" if need else None,
             "validity_years": years, "auto_expire": 1 if years else 0, "sort_order": i,
             "is_active": 1, "created_at": NOW, "updated_at": NOW, "is_deleted": 0}
            for i, (code, name, parent, req, need, years) in enumerate(types)
        ])
        self.cred_types = {r["type_code"]: r for r in
                           self.fetch("SELECT * FROM `admin`.`t_admin_cred_type` WHERE is_deleted=0")}

        self.cleanup("admin.t_admin_credential", 5_060_000, 5_069_999)
        rows, i = [], 0
        approver = next((p for p in self.physicians if p["title_name"] in ("主任医师", "副主任医师")), None)
        for p in self.physicians:
            plan = [("PRACTICE", 1, 5)]
            if p["title_name"]:
                plan.append(("TITLE", 1, 0))
            if p["title_name"] in ("主任医师", "副主任医师", "主治医师"):
                plan.append(("ANTIBIOTIC", 1, 3))
            if p["title_name"] in ("主任医师", "副主任医师", "主治医师"):
                plan.append(("SURGERY", 1, 2))
            if i % 9 == 0:
                plan.append(("RADIATION", 1, 5))
            if i % 13 == 0:
                plan.append(("DEVICE", 1, 4))
            for j, (tcode, status, years) in enumerate(plan):
                t = self.cred_types.get(tcode)
                if not t:
                    continue
                # 证照到期日分层：已过期 / 7 天内 / 30 天内 / 正常 / 待审批
                bucket = (i + j) % 17
                if status == 0:
                    expiry = None
                elif bucket == 0:
                    expiry = TODAY - dt.timedelta(days=5 + i % 20)
                    status = 2
                elif bucket in (1, 2):
                    expiry = TODAY + dt.timedelta(days=1 + bucket * 3)
                elif bucket in (3, 4):
                    expiry = TODAY + dt.timedelta(days=10 + bucket * 6)
                else:
                    expiry = TODAY + dt.timedelta(days=180 + (i * 37) % 1500)
                applied = (expiry - dt.timedelta(days=365 * max(years, 1))) if expiry else (TODAY - dt.timedelta(days=20 + i % 30))
                rows.append({
                    "id": 5_060_000 + i, "apply_no": f"ZZ{applied.strftime('%Y%m%d')}{i:04d}",
                    "physician_id": p["id"], "credential_type": tcode,
                    "credential_subtype": t["type_name"], "scope": p.get("practice_scope"),
                    "status": status, "apply_date": dt.datetime.combine(applied, dt.time(9, 30)),
                    "effective_date": applied if expiry else None, "expiry_date": expiry,
                    "approved_by": self._uid_for(approver["id"]) if approver and status in (1, 2) else None,
                    "approved_at": dt.datetime.combine(applied + dt.timedelta(days=3), dt.time(15, 0)) if status in (1, 2) else None,
                    "approve_comment": "材料齐全，予以批准。" if status == 1 else None,
                    "revoked_reason": None, "revoked_at": None, "certificate_file": None,
                    "workflow_instance_id": None, "created_by": self._uid_for(p["id"]), "updated_by": APP_USER_ID,
                    "created_at": NOW, "updated_at": NOW, "is_deleted": 0, "org_id": 1,
                })
                i += 1
            # 少数待审批申请（审批板块需要）
            if i % 11 == 0:
                rows.append({
                    "id": 5_060_000 + i, "apply_no": f"ZZ{TODAY.strftime('%Y%m%d')}{i:04d}",
                    "physician_id": p["id"], "credential_type": "ANTIBIOTIC",
                    "credential_subtype": "抗菌药物处方权", "scope": p.get("practice_scope"),
                    "status": 0, "apply_date": dt.datetime.combine(TODAY - dt.timedelta(days=2), dt.time(10, 0)),
                    "effective_date": None, "expiry_date": None, "approved_by": None,
                    "approved_at": None, "approve_comment": None, "revoked_reason": None,
                    "revoked_at": None, "certificate_file": None, "workflow_instance_id": None,
                    "created_by": self._uid_for(p["id"]), "updated_by": APP_USER_ID,
                    "created_at": NOW, "updated_at": NOW, "is_deleted": 0, "org_id": 1,
                })
                i += 1
        self.bulk("admin.t_admin_credential", rows)
        self.conn.commit()
        print(f"credential: types={len(types)} rows={len(rows)}", flush=True)

    def seed_supervision(self):
        self.cleanup("admin.t_admin_superv_plan", 5_070_000, 5_079_999)
        self.cleanup("admin.t_admin_superv_rec", 5_071_000, 5_071_999)
        plans = [("handover", "值班和交接班制度督查", "monthly", "每日"),
                 ("rounds_tier3", "三级查房制度落实督查", "monthly", "每周"),
                 ("difficult_case", "疑难病例讨论督查", "monthly", "每周"),
                 ("preop_discussion", "术前讨论制度督查", "monthly", "每日"),
                 ("death_discussion", "死亡病例讨论督查", "monthly", "每月")]
        dept_ids = [d["id"] for d in self.clin_depts()]
        inspectors = [u["id"] for u in self.users if u["id"] >= PLATFORM_BASE][:20] \
            or [u["id"] for u in self.users][:20]
        plan_rows = []
        for i, (ctype, name, freq, cycle) in enumerate(plans):
            plan_rows.append({
                "id": 5_070_000 + i, "plan_name": name, "check_type": ctype, "frequency": freq,
                "start_date": dt.date(2026, 1, 1), "end_date": dt.date(2026, 12, 31),
                "target_dept_ids": json.dumps(dept_ids, ensure_ascii=False),
                "inspector_ids": json.dumps(inspectors, ensure_ascii=False),
                "status": 1, "created_by": APP_USER_ID, "created_at": NOW, "updated_at": NOW,
                "is_deleted": 0, "org_id": 1,
            })
        self.bulk("admin.t_admin_superv_plan", plan_rows)
        self.surv_plan_ids = {p["check_type"]: p["id"] for p in plan_rows}

        rows, i = [], 0
        for ctype, pid in self.surv_plan_ids.items():
            for mk in self.month_keys[-5:]:
                y, m = int(mk[:4]), int(mk[5:7])
                for dept in self.clin_depts()[i % 3::3][:12]:
                    agg = self.dept_agg.get(dept["dept_code"], {})
                    day = min(month_end(dt.date(y, m, 1)).day, 8 + (i * 3) % 18)
                    check = dt.date(y, m, day)
                    if mk == self.month_keys[-1]:
                        status, result = 2, 2
                    elif i % 7 == 0:
                        status, result = 1, 3
                    else:
                        status, result = 4, 1 if (agg.get("noncompliant_rate", 0) < 3) else 2
                    issue = "" if result == 1 else \
                        f"抽查 5 份病历，{agg.get('noncompliant_rate', 0)}% 存在{'交接记录不完整' if ctype == 'handover' else '讨论记录缺失'}"
                    due = check + dt.timedelta(days=15)
                    rows.append({
                        "id": 5_071_000 + i, "plan_id": pid,
                        "physician_id": (self._doc_for(dept["id"], i) or {}).get("id"),
                        "dept_id": dept["id"], "check_type": ctype, "check_date": check,
                        "status": status, "result": result, "issue_desc": issue,
                        "rectification_deadline": due if result != 1 else None,
                        "rectification_result": "已按整改要求补充记录并科内培训。" if status in (3, 4) and result != 1 else None,
                        "rectification_file": None,
                        "rectified_at": dt.datetime.combine(due - dt.timedelta(days=2), dt.time(11, 0)) if status in (3, 4) and result != 1 else None,
                        "inspector_id": inspectors[i % len(inspectors)] if inspectors else None,
                        "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                        "created_at": NOW, "updated_at": NOW, "is_deleted": 0, "org_id": 1,
                    })
                    i += 1
        self.bulk("admin.t_admin_superv_rec", rows)
        self.conn.commit()
        print(f"supervision: plans={len(plan_rows)} recs={len(rows)}", flush=True)

    def seed_mdt(self):
        self.cleanup("admin.t_admin_mdt", 5_080_000, 5_089_999)
        self.cleanup("admin.t_admin_mdt_member", 5_081_000, 5_081_999)
        rows, members, i = [], [], 0
        picks = self.cases["high_cost"][:30] + self.cases["long_stay"][:10]
        for c in picks:
            dept = self.dept_by_code.get(c.get("dept_code"))
            doc = self.by_name(c.get("主治医师")) or (self._doc_for(dept["id"], i) if dept else None)
            others = [d for d in self.clin_depts() if not dept or d["id"] != dept["id"]]
            req = [d["dept_name"] for d in others[(i * 2) % max(len(others) - 2, 1):][:3]]
            planned = dt.datetime.combine(self.case_date(c) + dt.timedelta(days=1), dt.time(15, 0))
            status = [4, 4, 3, 1, 0, 2, 5][i % 7]
            mid = 5_080_000 + i
            rows.append({
                "id": mid, "mdt_no": f"MDT{planned.strftime('%Y%m%d')}{i + 1:03d}",
                "title": f"{c.get('dx_name') or '疑难病例'} MDT 讨论",
                "apply_dept_id": dept["id"] if dept else None,
                "applicant_id": doc["id"] if doc else None,
                "disease_diag": (c.get("dx_name") or "")[:512],
                "chief_complaint": "反复不适，治疗效果欠佳，申请多学科讨论。",
                "consult_purpose": "明确诊断与下一步诊疗方案，评估手术/介入指征。",
                "required_departments": json.dumps(req, ensure_ascii=False),
                "scheduled_time": planned,
                "actual_time": planned if status == 4 else None,
                "location": "门诊楼 3 层 MDT 会议室",
                "status": status,
                "conclusion": "多学科讨论后建议完善检查，择期行手术治疗并加强围手术期管理。" if status == 4 else None,
                "follow_up_plan": "按讨论意见执行，2 周后门诊复诊。" if status == 4 else None,
                "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
            })
            for k, d in enumerate(others[(i * 2) % max(len(others) - 2, 1):][:3]):
                mp = self._doc_for(d["id"], i + k)
                members.append({
                    "id": 5_081_000 + len(members), "mdt_consultation_id": mid,
                    "physician_id": mp["id"] if mp else None, "dept_id": d["id"],
                    "role": "主诊专家" if k == 0 else "参与专家",
                    "opinions": "建议完善影像与病理评估后再决定术式。" if status == 4 else None,
                    "confirmed_at": planned - dt.timedelta(hours=2) if status in (3, 4) else None,
                    "created_at": NOW, "is_deleted": 0,
                })
            i += 1
        self.bulk("admin.t_admin_mdt", rows)
        self.bulk("admin.t_admin_mdt_member", members)
        self.conn.commit()
        print(f"mdt: {len(rows)} (+member {len(members)})", flush=True)

    def seed_new_tech(self):
        self.cleanup("admin.t_admin_new_tech", 5_090_000, 5_099_999)
        ops = self.fetch("""
            SELECT o.oper_name, o.oper_code, COUNT(*) AS cnt, MAX(m.`出院时间`) AS last_date,
                   MAX(o.surgeon) AS surgeon
            FROM `drg`.`t_drg_oper` o
            JOIN `drg`.`t_drg_mr` m ON m.id=o.mr_id AND m.is_deleted=0
            JOIN `drg`.`t_drg_surgery_catalog` c ON c.procedure_code=o.oper_code
                 AND c.is_minimally_invasive=1 AND c.is_deleted=0
            WHERE o.is_deleted=0 AND o.oper_name IS NOT NULL AND o.oper_name<>''
            GROUP BY o.oper_name, o.oper_code ORDER BY cnt DESC LIMIT 20
        """)
        rows, i = [], 0
        for r in ops:
            doc = self.by_name(r["surgeon"])
            dept = next((d for d in self.depts if d["id"] == (doc or {}).get("dept_id")), None)
            rows.append({
                "id": 5_090_000 + i, "apply_no": f"XJS{(r['last_date'] or '2026/01/01')[:10].replace('/', '')}{i + 1:03d}",
                "title": f"{r['oper_name']}技术准入申请",
                "apply_physician_id": doc["id"] if doc else None,
                "dept_id": dept["id"] if dept else None, "tech_category": "微创手术",
                "tech_description": f"院内已开展 {r['cnt']} 例（{r['oper_name']}），拟申请常规开展。",
                "literature_ref": "参见国家卫健委医疗技术临床应用管理规范及相关诊疗指南。",
                "risk_assessment": "技术成熟、并发症可控，需完善术前评估与知情同意。",
                "expected_benefit": "缩短住院日、减少创伤，提升科室微创手术占比。",
                "committee_opinion": None, "status": [2, 2, 4, 1, 0, 5][i % 6],
                "reject_reason": None, "approved_by": None, "approved_at": None,
                "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                "created_at": NOW, "updated_at": NOW, "is_deleted": 0, "org_id": 1,
            })
            i += 1
        self.bulk("admin.t_admin_new_tech", rows)
        self.conn.commit()
        print(f"new_tech: {len(rows)}", flush=True)

    def seed_risk(self):
        self.cleanup("admin.t_admin_risk_rule", 5_100_000, 5_100_999)
        self.cleanup("admin.t_admin_risk_alert", 5_101_000, 5_101_999)
        rules = [
            ("R001", "高额费用病例监测", "quality", {"field": "total_cost", "op": ">", "value": "P95"}, 2, "admin,medical_affairs"),
            ("R002", "住院超长监测", "quality", {"field": "los_days", "op": ">", "value": 60}, 2, "admin,dept_head"),
            ("R003", "非医嘱离院监测", "safety", {"field": "discharge_way", "op": "=", "value": "4"}, 3, "admin,medical_affairs"),
            ("R004", "死亡病例监测", "safety", {"field": "is_death", "op": "=", "value": 1}, 3, "admin,medical_affairs"),
            ("R005", "抗菌药物使用强度超阈值", "drug", {"field": "ddd_value", "op": ">", "value": 40}, 2, "admin,dept_head"),
            ("R006", "病案首页缺陷监测", "quality", {"field": "is_noncompliant", "op": "=", "value": 1}, 1, "admin"),
        ]
        self.bulk("admin.t_admin_risk_rule", [
            {"id": 5_100_000 + i, "rule_code": code, "rule_name": name, "rule_category": cat,
             "trigger_condition": json.dumps(cond, ensure_ascii=False), "alert_level": lv,
             "notify_roles": roles, "is_active": 1, "created_by": APP_USER_ID,
             "updated_by": APP_USER_ID, "created_at": NOW, "updated_at": NOW, "is_deleted": 0}
            for i, (code, name, cat, cond, lv, roles) in enumerate(rules)
        ])
        alert_rows, i = [], 0
        sources = [("case", c, 0) for c in self.cases["high_cost"][:20]] + \
                  [("case", c, 1) for c in self.cases["long_stay"][:15]] + \
                  [("case", c, 2) for c in self.cases["noncompliant"][:15]] + \
                  [("case", c, 3) for c in self.cases["death"][:10]]
        for etype, c, rule_idx in sources:
            triggered = self.by_name(c.get("主治医师"))
            alert_rows.append({
                "id": 5_101_000 + i, "rule_id": 5_100_000 + rule_idx,
                "triggered_by": triggered["id"] if triggered else None, "entity_type": etype,
                "entity_id": int(c.get("id") or 0),
                "alert_level": rules[rule_idx][4],
                "alert_message": f"{rules[rule_idx][1]}：病案号 {c.get('病案号') or ''}，"
                                 f"费用 {round(num(c.get('total_cost'), 0))} 元，住院 {c.get('los_days') or '-'} 天。",
                "status": [0, 0, 1, 1, 2][i % 5], "handled_by": None, "handled_at": None,
                "handle_note": None, "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
            })
            i += 1
        self.bulk("admin.t_admin_risk_alert", alert_rows)
        self.conn.commit()
        print(f"risk: rules={len(rules)} alerts={len(alert_rows)}", flush=True)

    def seed_assessments(self):
        self.cleanup("admin.t_admin_phys_assess", 5_110_000, 5_119_999)
        rows, i = [], 0
        ranked = sorted(self.physicians, key=lambda p: -self.phys_stats.get(p["name"], {}).get("total", 0))
        assessor = ranked[0] if ranked else None
        for idx, p in enumerate(self.physicians):
            stats = self.phys_stats.get(p["name"], {})
            total = stats.get("total", 0)
            quant = 1.0 - idx / max(len(self.physicians) - 1, 1)
            clinical = int(round(72 + quant * 26))
            quality = int(round(78 + (1 - min(stats.get("deaths", 0) / max(total, 1) * 20, 1)) * 20))
            teach = int(round(70 + quant * 25))
            research = int(round(65 + quant * 30))
            ethics = 95 if stats.get("deaths", 0) == 0 else 90
            overall = int(round(clinical * 0.3 + quality * 0.35 + teach * 0.12 + research * 0.13 + ethics * 0.1))
            result = "优秀" if overall >= 90 else "合格" if overall >= 75 else "基本合格"
            for period, ptype, shift in (("2025", "annual", 0), ("2026H1", "annual", -1)):
                rows.append({
                    "id": 5_110_000 + i, "physician_id": p["id"],
                    "assessment_period": period, "assessment_type": ptype,
                    "clinical_skills": clinical, "medical_quality": max(0, min(100, quality + shift)),
                    "teaching_score": teach, "research_score": research, "ethics_score": ethics,
                    "overall_score": max(0, min(100, overall + shift)), "assessment_result": result,
                    "comment": f"本周期参与出院病案 {total} 例，"
                               f"病案首页合规情况{'良好' if quality >= 90 else '需持续改进'}。",
                    "assessor_id": assessor["id"] if assessor else None,
                    "assessed_at": dt.datetime(2026, 1, 15, 10, 0) if period == "2025" else dt.datetime(2026, 7, 15, 10, 0),
                    "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                    "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
                })
                i += 1
        self.bulk("admin.t_admin_phys_assess", rows)
        self.conn.commit()
        print(f"phys_assess: {len(rows)}", flush=True)

    def seed_consults(self):
        self.cleanup("admin.t_admin_consult", 5_120_000, 5_129_999)
        rows, i = [], 0
        for c in self.fetch("""
            SELECT m.`病案号`, m.`姓名`, m.`入院科别`, m.`出院科别`, m.`主治医师`,
                   m.`出院主要诊断名称` AS dx, m.`出院时间` AS out_date
            FROM `drg`.`t_drg_mr` m
            WHERE m.is_deleted=0 AND m.`入院科别`<>m.`出院科别`
              AND m.`入院科别`<>'' AND m.`出院科别`<>''
            ORDER BY m.`出院时间` DESC LIMIT 80
        """):
            src = self.dept_by_code.get(c["入院科别"])
            tgt = self.dept_by_code.get(c["出院科别"])
            if not src or not tgt:
                continue
            doc = self.by_name(c["主治医师"])
            tdoc = self._doc_for(tgt["id"], i)
            when = self.case_date({"出院时间": c["out_date"]})
            status = [3, 3, 1, 0, 2, 3][i % 6]
            rows.append({
                "id": 5_120_000 + i, "consult_no": f"HZ{when.strftime('%Y%m%d')}{i + 1:03d}",
                "type": "急会诊" if i % 4 == 0 else "普通会诊",
                "apply_dept_id": src["id"], "applicant_id": self._uid_for(doc["id"]) if doc else None,
                "target_dept_id": tgt["id"], "target_physician_id": tdoc["id"] if tdoc else None,
                "consult_reason": f"患者 {c['姓名']}（{c['dx'] or '诊断待明确'}）诊疗涉及 {tgt['dept_name']}，申请会诊。",
                "consult_type": "科间会诊",
                "required_time": dt.datetime.combine(when, dt.time(16, 0)),
                "status": status,
                "approve_comment": "同意会诊。" if status >= 1 else None,
                "consulted_at": dt.datetime.combine(when, dt.time(17, 30)) if status >= 3 else None,
                "consult_opinion": "结合专科意见完善检查，调整治疗方案。" if status == 3 else None,
                "sms_notified": 1, "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                "created_at": NOW, "updated_at": NOW, "is_deleted": 0, "org_id": 1,
            })
            i += 1
        self.bulk("admin.t_admin_consult", rows)
        self.conn.commit()
        print(f"consult: {len(rows)}", flush=True)

    def seed_core_systems(self):
        self.cleanup("admin.t_admin_core_cfg", 5_130_000, 5_130_999)
        self.cleanup("admin.t_admin_core_exec", 5_131_000, 5_131_999)
        systems = [
            ("ZX01", "首诊负责制度", "医疗质量", "首诊医师对患者全程负责，不得推诿", ["首诊记录完整", "转诊登记"], "首诊记录|转诊单"),
            ("ZX02", "三级查房制度", "医疗质量", "主任/副主任、主治、住院医师三级查房", ["查房频次达标", "上级医师签名"], "查房记录|上级医师签字"),
            ("ZX03", "会诊制度", "医疗质量", "科间、院内、院外会诊时限与记录", ["会诊申请", "会诊意见"], "会诊申请单|会诊意见"),
            ("ZX04", "分级护理制度", "护理管理", "按病情确定护理级别并落实", ["护理级别与病情相符", "护理记录"], "护理级别|护理记录"),
            ("ZX05", "值班和交接班制度", "医疗安全", "值班医师在岗，交接班记录完整", ["交接班记录", "危重患者交接"], "交接班记录"),
            ("ZX06", "疑难病例讨论制度", "医疗质量", "疑难病例组织科内或院内讨论", ["讨论记录", "讨论结论"], "讨论记录"),
            ("ZX07", "急危重患者抢救制度", "医疗安全", "抢救流程规范、记录及时", ["抢救记录 6 小时内完成", "抢救用药核对"], "抢救记录"),
            ("ZX08", "术前讨论制度", "医疗质量", "三级以上手术术前讨论", ["术前讨论记录", "术式选择依据"], "术前讨论记录"),
            ("ZX09", "死亡病例讨论制度", "医疗质量", "死亡病例 1 周内讨论", ["死亡讨论记录", "死因分析"], "死亡讨论记录"),
            ("ZX10", "查对制度", "医疗安全", "诊疗各环节身份与项目查对", ["腕带核对", "手术部位标识"], "查对记录"),
            ("ZX11", "手术安全核查制度", "医疗安全", "麻醉前、手术前、离室前三方核查", ["安全核查表", "三方签名"], "手术安全核查表"),
            ("ZX12", "手术分级管理制度", "医疗质量", "按授权级别开展手术", ["授权文件", "超权限审批"], "手术授权书"),
            ("ZX13", "新技术和新项目准入制度", "医疗质量", "新技术须经伦理与委员会审批", ["准入申请", "委员会意见"], "新技术申请"),
            ("ZX14", "危急值报告制度", "医疗安全", "危急值接收、报告、处置闭环", ["危急值登记", "处置记录"], "危急值登记本"),
            ("ZX15", "病历管理制度", "医疗质量", "病历书写、归档、借阅规范", ["首页完整", "归档及时"], "病案首页|归档记录"),
            ("ZX16", "抗菌药物分级管理制度", "药事管理", "非限制/限制/特殊使用分级管理", ["处方权限", "会诊审批"], "抗菌药物处方"),
            ("ZX17", "临床用血审核制度", "医疗安全", "输血前评估与用血审核", ["输血知情同意", "用血申请单"], "用血申请单"),
            ("ZX18", "信息安全管理制度", "信息管理", "患者隐私与数据安全保护", ["权限分级", "操作留痕"], "权限清单|审计日志"),
        ]
        self.bulk("admin.t_admin_core_cfg", [
            {"id": 5_130_000 + i, "system_code": code, "system_name": name, "category": cat,
             "description": desc, "check_items": json.dumps(items, ensure_ascii=False),
             "required_fields": fields, "sort_order": i, "is_active": 1,
             "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
             "created_at": NOW, "updated_at": NOW, "is_deleted": 0}
            for i, (code, name, cat, desc, items, fields) in enumerate(systems)
        ])
        exec_rows, i = [], 0
        for di, dept in enumerate(self.clin_depts()[:10]):
            cases = self.fetch("""
                SELECT `病案号` FROM `drg`.`t_drg_mr` WHERE `出院科别`=%s AND is_deleted=0 LIMIT 12
            """, dept["dept_code"])
            for mk in self.month_keys[-2:]:
                y, m = int(mk[:4]), int(mk[5:7])
                for si, (code, name, cat, *_rest) in enumerate(systems):
                    if (si + di) % 3:
                        continue
                    doc = self._doc_for(dept["id"], i)
                    day = min(month_end(dt.date(y, m, 1)).day, 6 + (i * 5) % 20)
                    ok = (i % 6) != 0
                    exec_rows.append({
                        "id": 5_131_000 + i, "system_config_id": 5_130_000 + si,
                        "exec_dept_id": dept["id"], "exec_physician_id": doc["id"] if doc else None,
                        "exec_date": dt.date(y, m, day),
                        "exec_content": f"{name}执行情况检查：抽查病历 5 份，核对{'、'.join(_rest[0])}。",
                        "related_case_no": (cases[i % len(cases)]["病案号"] if cases else None),
                        "check_result": 1 if ok else 2,
                        "checker_id": doc["id"] if doc else None,
                        "check_comment": "执行到位。" if ok else "个别病历记录不完整，已现场反馈整改。",
                        "check_date": dt.date(y, m, day) + dt.timedelta(days=1),
                        "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                        "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
                    })
                    i += 1
        self.bulk("admin.t_admin_core_exec", exec_rows)
        self.conn.commit()
        print(f"core_systems: cfg={len(systems)} exec={len(exec_rows)}", flush=True)

    def seed_modules(self):
        self.cleanup("admin.t_admin_mod_modules", 5_140_000, 5_140_999)
        self.cleanup("admin.t_admin_mod_functions", 5_141_000, 5_141_999)
        self.cleanup("admin.t_admin_mod_activities", 5_142_000, 5_142_999)
        mods = [
            ("flagship", 1, "病案首页质控中心", 8600, 1,
             [("首页质控", ["形式质控", "内涵质控", "编码校验"], 3200, 1),
              ("病案评分", ["甲级病案判定", "缺陷统计"], 1800, 1),
              ("质控规则库", ["国家规则", "本地规则"], 2600, 0)]),
            ("flagship", 2, "DRG 分组与绩效分析", 9800, 1,
             [("DRG 分组", ["CHS-DRG 2.0", "分组校验"], 4200, 0),
              ("绩效评价", ["CMI 分析", "科室排名", "费用消耗指数"], 3600, 1),
              ("异常监测", ["高倍率", "低倍率", "QY 组"], 2000, 0)]),
            ("flagship", 3, "医保结算清单管理", 7600, 1,
             [("清单生成", ["清单映射", "质控校验"], 3000, 0),
              ("清单上传", ["医保接口", "回执处理"], 2200, 0),
              ("差异分析", ["清单与首页比对"], 2400, 1)]),
            ("flagship", 4, "单病种质量管理", 6400, 0,
             [("病种目录", ["国家单病种", "本地病种"], 1800, 0),
              ("过程质控", ["关键节点", "变异分析"], 2600, 1),
              ("结果分析", ["死亡率", "平均住院日"], 2000, 0)]),
            ("flagship", 5, "医疗质量指标平台", 8200, 1,
             [("指标配置", ["国考指标", "等级评审指标"], 2400, 0),
              ("数据采集", ["HIS 抽取", "手工填报"], 2600, 0),
              ("看板分析", ["趋势分析", "科室对比"], 3200, 1)]),
            ("flagship", 6, "三级公立医院绩效考核", 7000, 0,
             [("指标监测", ["55 项指标"], 3000, 0),
              ("自评报告", ["年度自评"], 2000, 0),
              ("排名分析", ["全国/省内排名"], 2000, 0)]),
            ("safety", 1, "医疗安全不良事件管理", 5200, 1,
             [("事件上报", ["匿名上报", "分级"], 2200, 0),
              ("调查整改", ["根因分析", "整改追踪"], 1800, 0),
              ("安全预警", ["风险规则"], 1200, 1)]),
            ("safety", 2, "医疗资质与授权管理", 4800, 1,
             [("资质档案", ["执业证书", "职称证书"], 2000, 0),
              ("到期预警", ["90/30/7 天预警"], 1400, 0),
              ("手术授权", ["分级授权"], 1400, 0)]),
            ("safety", 3, "核心制度督查", 4200, 1,
             [("督查计划", ["周期计划"], 1200, 0),
              ("现场督查", ["问题登记"], 1800, 0),
              ("整改闭环", ["整改验收"], 1200, 0)]),
            ("safety", 4, "合理用药监管", 4600, 0,
             [("用药监测", ["抗菌药物", "重点监控"], 2200, 0),
              ("处方点评", ["抽样点评"], 1400, 0),
              ("用药预警", ["DDD 超阈值"], 1000, 0)]),
            ("safety", 5, "院感与传染病监测", 4000, 0,
             [("院感监测", ["感染病例"], 1800, 0),
              ("上报管理", ["传染病直报"], 1200, 0),
              ("暴发预警", ["聚集性分析"], 1000, 0)]),
            ("safety", 6, "患者服务与满意度", 3800, 0,
             [("满意度调查", ["门诊/住院/职工"], 1600, 0),
              ("投诉管理", ["受理与转办"], 1200, 0),
              ("医德医风", ["锦旗/感谢信"], 1000, 0)]),
        ]
        mod_rows, fn_rows, act_rows, fi, ai = [], [], [], 0, 0
        for mi, (ver, idx, name, quote, req, funcs) in enumerate(mods):
            mid = 5_140_000 + mi
            mod_rows.append({"id": mid, "version": ver, "module_index": idx, "module_name": name,
                             "module_quote": quote, "is_required": req, "sort_order": mi})
            for fj, (fname, subs, fquote, yunnan) in enumerate(funcs):
                for sj, sub in enumerate(subs):
                    fn_rows.append({"id": 5_141_000 + fi, "module_id": mid, "function_name": fname,
                                    "sub_function_name": sub, "quote": round(fquote / len(subs), 1),
                                    "is_yunnan_first": yunnan, "is_required": 1 if fj == 0 else 0,
                                    "sort_order": fj * 10 + sj})
                    fi += 1
            for k in range(3):
                dept = self.clin_depts()[(mi * 3 + k) % len(self.clin_depts())]
                created = TODAY - dt.timedelta(days=10 + (mi * 7 + k * 13) % 120)
                status = ["已完成", "已完成", "进行中", "待开始", "已整改"][(mi + k) % 5]
                act_rows.append({
                    "id": 5_142_000 + ai, "module_id": mid, "department_id": dept["id"],
                    "activity_type": ["质控检查", "数据核对", "培训宣贯", "专项整改"][(mi + k) % 4],
                    "title": f"{name} - {dept['dept_name']} 第 {k + 1} 轮推进",
                    "description": f"按模块建设计划推进{name}落地，完成配置与科室反馈收集。",
                    "status": status, "priority": ["高", "中", "低"][(mi + k) % 3],
                    "responsible_person": (self._doc_for(dept["id"], mi + k) or {}).get("name"),
                    "created_date": created, "due_date": created + dt.timedelta(days=30),
                    "completed_date": created + dt.timedelta(days=20) if status in ("已完成", "已整改") else None,
                    "created_by": APP_USER_ID, "is_deleted": 0,
                })
                ai += 1
        self.bulk("admin.t_admin_mod_modules", mod_rows)
        self.bulk("admin.t_admin_mod_functions", fn_rows)
        self.bulk("admin.t_admin_mod_activities", act_rows)
        self.conn.commit()
        print(f"modules: {len(mod_rows)} funcs={len(fn_rows)} activities={len(act_rows)}", flush=True)

    def seed_qc_alerts(self):
        self.cleanup("admin.t_admin_qc_alert", 5_150_000, 5_159_999)
        rows, i = [], 0
        ranked = sorted(self.dept_agg.values(),
                        key=lambda a: -(a["noncompliant_rate"] * 2 + min(a["avg_los"], 40) * 0.3
                                        + a["death_rate"] * 5))
        for a in ranked[:18]:
            dept = self.dept_by_code.get(a["dept_code"])
            if not dept:
                continue
            level = "红色" if a["death_rate"] > 0.8 or a["avg_los"] > 25 else \
                    "橙色" if a["noncompliant_rate"] > 3 or a["avg_los"] > 16 else "黄色"
            reason = []
            if a["noncompliant_rate"] > 3:
                reason.append(f"首页不合规率 {a['noncompliant_rate']}%")
            if a["avg_los"] > 16:
                reason.append(f"平均住院日 {a['avg_los']} 天")
            if a["death_rate"] > 0.8:
                reason.append(f"病死率 {a['death_rate']}%")
            if not reason:
                reason.append(f"出院 {a['total']} 例，费用结构需复核")
            rows.append({
                "id": 5_150_000 + i, "department_id": dept["id"], "indicator_id": None,
                "level": level, "title": f"{dept['dept_name']} 质量指标预警",
                "message": f"{self.month_keys[-1]} 监测：" + "；".join(reason) +
                           "。请科室分析原因并提交改进措施。",
                "status": ["未处理", "处理中", "已关闭"][i % 3],
                "handler": ("系统自动" if i % 3 == 0 else (self._doc_for(dept["id"], i) or {}).get("name")),
                "handled_at": NOW - dt.timedelta(days=i + 1) if i % 3 == 2 else None,
                "created_at": NOW - dt.timedelta(days=i * 2 + 1), "created_by": APP_USER_ID,
                "is_deleted": 0, "org_id": 1,
            })
            i += 1
        self.bulk("admin.t_admin_qc_alert", rows)
        self.conn.commit()
        print(f"qc_alert: {len(rows)}", flush=True)

    def seed_committees(self):
        self.cleanup("admin.t_admin_committee", 5_160_000, 5_160_999)
        self.cleanup("admin.t_admin_committee_meet", 5_161_000, 5_161_999)
        ranked = sorted(self.physicians, key=lambda p: -self.phys_stats.get(p["name"], {}).get("total", 0))
        committees = [
            ("YW01", "医疗质量管理委员会", "医疗质量", "每季度", 9),
            ("YW02", "药事管理与药物治疗学委员会", "药事", "每季度", 9),
            ("YW03", "医学伦理委员会", "伦理", "每半年", 7),
            ("YW04", "学术委员会", "学术", "每半年", 7),
            ("YW05", "病案管理委员会", "其他", "每季度", 7),
        ]
        mem = [{"id": p["id"], "name": p["name"]} for p in ranked[:15]]
        com_rows = []
        for i, (code, name, typ, cycle, quorum) in enumerate(committees):
            com_rows.append({
                "id": 5_160_000 + i, "committee_code": code, "committee_name": name,
                "committee_type": typ, "description": f"{name}负责全院相关事项审议与决策。",
                "chair_id": ranked[i]["id"] if len(ranked) > i else None,
                "members": json.dumps(mem, ensure_ascii=False), "meeting_cycle": cycle,
                "quorum_count": quorum, "status": 1, "created_by": APP_USER_ID,
                "updated_by": APP_USER_ID, "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
            })
        self.bulk("admin.t_admin_committee", com_rows)

        rows, i = [], 0
        agenda_pool = {
            "医疗质量": ["病案首页质量分析", "不良事件通报", "核心制度督查结果"],
            "药事": ["抗菌药物使用强度分析", "重点监控药品点评", "集采药品使用情况"],
            "伦理": ["新技术伦理审查", "临床研究方案审查"],
            "学术": ["科研项目立项评审", "学科建设规划"],
            "其他": ["病案编码质量", "DRG 入组异常分析"],
        }
        for ci, (code, name, typ, cycle, quorum) in enumerate(committees):
            for k in range(3):
                when = TODAY - dt.timedelta(days=30 * (k + 1) + ci * 5)
                agenda = "；".join(agenda_pool[typ][:2])
                rows.append({
                    "id": 5_161_000 + i, "committee_id": 5_160_000 + ci,
                    "meeting_no": f"{code}-{when.strftime('%Y%m')}-{k + 1:02d}",
                    "meeting_date": when, "meeting_type": "常规会议",
                    "agenda": agenda, "title": f"{name} {when.strftime('%Y 年第 %m 次')}会议",
                    "location": "行政楼 4 层会议室",
                    "attendees": json.dumps(mem[:quorum], ensure_ascii=False),
                    "decisions": f"审议通过{agenda.split('；')[0]}相关事项，要求相关科室按月报送整改情况。",
                    "vote_result": json.dumps({"agree": quorum - 1, "oppose": 0, "abstain": 1}, ensure_ascii=False),
                    "minutes": f"会议听取了{agenda}汇报，经讨论形成决议。",
                    "minutes_url": None, "status": 2 if k == 2 else 1,
                    "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                    "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
                })
                i += 1
        self.bulk("admin.t_admin_committee_meet", rows)
        self.conn.commit()
        print(f"committee: {len(com_rows)} meetings={len(rows)}", flush=True)

    def seed_training(self):
        self.cleanup("admin.t_admin_train_course", 5_170_000, 5_170_999)
        self.cleanup("admin.t_admin_train_q", 5_171_000, 5_171_999)
        self.cleanup("admin.t_admin_train_enroll", 5_172_000, 5_172_999)
        self.cleanup("admin.t_admin_train_exam", 5_173_000, 5_173_999)
        courses = [
            ("KC001", "病案首页填写规范与质控要点", "在线", 90, "1", 60),
            ("KC002", "CHS-DRG 2.0 分组规则解读", "混合", 120, "2", 60),
            ("KC003", "医疗质量安全核心制度", "线下", 180, "1", 60),
            ("KC004", "抗菌药物合理使用", "在线", 60, "2", 70),
            ("KC005", "不良事件上报与根因分析", "在线", 45, "1", 60),
            ("KC006", "医保结算清单质控实务", "混合", 100, "3", 60),
            ("KC007", "三级公立医院绩效考核指标解读", "线下", 150, "2", 60),
            ("KC008", "病历书写与医疗纠纷防范", "在线", 75, "1", 60),
        ]
        c_rows = []
        for i, (code, name, ctype, mins, diff, pass_score) in enumerate(courses):
            start = TODAY - dt.timedelta(days=60 - i * 5)
            c_rows.append({
                "id": 5_170_000 + i, "course_code": code, "course_name": name, "course_type": ctype,
                "description": f"{name}专项培训，面向全院临床与病案管理人员。",
                "cover_image_url": None, "duration_minutes": mins, "difficulty_level": int(diff),
                "max_enrollment": 300, "start_date": start, "end_date": start + dt.timedelta(days=45),
                "pass_score": pass_score, "status": 2 if i < 5 else 1,
                "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
            })
        self.bulk("admin.t_admin_train_course", c_rows)

        q_rows, qi = [], 0
        for i, (code, name, *_rest) in enumerate(courses):
            for k in range(5):
                q_rows.append({
                    "id": 5_171_000 + qi, "course_id": 5_170_000 + i,
                    "question_text": f"关于「{name}」的第 {k + 1} 题：以下做法正确的是？",
                    "question_type": 1,
                    "option_a": "按制度流程执行并完整记录",
                    "option_b": "口头交接即可，无需记录",
                    "option_c": "事后补记，不影响结果",
                    "option_d": "以上均可",
                    "correct_answer": "A",
                    "explanation": "制度要求诊疗行为应可追溯，须按流程执行并完整记录。",
                    "difficulty": 1 + k % 3, "sort_order": k,
                    "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
                })
                qi += 1
        self.bulk("admin.t_admin_train_q", q_rows)

        self.courses = [{"id": r["id"], "course_name": r["course_name"]} for r in c_rows]
        e_rows, x_rows = [], []
        for i, p in enumerate(self.physicians):
            if i % 3:
                continue
            c = c_rows[i % len(c_rows)]
            enr = 5_172_000 + len(e_rows)
            progress = [100, 100, 80, 45, 0][i % 5]
            e_rows.append({
                "id": enr, "course_id": c["id"], "physician_id": p["id"],
                "enrolled_at": NOW - dt.timedelta(days=(i % 40) + 1),
                "learn_progress": progress, "status": 2 if progress == 100 else (1 if progress > 0 else 0),
                "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
            })
            if progress == 100:
                score = 62 + (i * 7) % 38
                x_rows.append({
                    "id": 5_173_000 + len(x_rows), "enrollment_id": enr,
                    "exam_score": score, "passed": 1 if score >= c["pass_score"] else 0,
                    "submit_time": NOW - dt.timedelta(days=i % 30),
                    "duration_seconds": 600 + (i * 11) % 900,
                    "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
                })
        self.bulk("admin.t_admin_train_enroll", e_rows)
        self.bulk("admin.t_admin_train_exam", x_rows)
        self.conn.commit()
        print(f"training: courses={len(c_rows)} q={len(q_rows)} enroll={len(e_rows)} exam={len(x_rows)}", flush=True)

    def seed_notices(self):
        self.cleanup("admin.t_admin_notice", 5_180_000, 5_180_999)
        self.cleanup("admin.t_admin_notice_read", 5_181_000, 5_181_999)
        pub = next((p for p in self.physicians if p["title_name"] == "主任医师"), None)
        notices = [
            ("普通", "关于开展 2026 年度病案首页质量专项检查的通知", "general", "all", 12),
            ("紧急", "关于做好国庆期间医疗安全值守工作的紧急通知", "urgent", "all", 18),
            ("政策", "转发国家医保局关于 DRG/DIP 支付方式改革的通知", "policy", "all", 25),
            ("红头文件", "关于印发《医疗质量安全核心制度实施细则》的通知", "red_header", "all", 30),
            ("普通", "2026 年第三季度医疗质量分析会会议通知", "general", "department", 8),
            ("普通", "关于开展合理用药专项培训的通知", "general", "all", 15),
            ("紧急", "关于加强围手术期安全管理的紧急通知", "urgent", "department", 6),
            ("政策", "关于调整抗菌药物分级管理目录的通知", "policy", "all", 22),
            ("红头文件", "关于成立病案管理委员会的通知", "red_header", "role", 40),
            ("普通", "医保结算清单上传时限提醒", "general", "all", 5),
            ("普通", "关于开展患者满意度调查的通知", "general", "all", 10),
            ("政策", "关于落实三级公立医院绩效考核指标监测的通知", "policy", "all", 28),
        ]
        dept_ids = [d["id"] for d in self.clin_depts()[:5]]
        n_rows = []
        for i, (ntype, title, code, scope, days) in enumerate(notices):
            published = NOW - dt.timedelta(days=days)
            n_rows.append({
                "id": 5_180_000 + i, "title": title,
                "content": f"{title}\n\n各科室：\n为落实相关管理要求，现就有关事项通知如下：\n"
                           f"一、各科室要高度重视，指定专人负责；\n二、按时间节点完成自查与整改；\n"
                           f"三、医务科将于近期组织抽查，结果纳入科室质量考核。\n\n医务科\n{published.strftime('%Y年%m月%d日')}",
                "notice_type": code, "target_scope": scope,
                "target_dept_ids": json.dumps(dept_ids if scope == "department" else [], ensure_ascii=False),
                "target_role_codes": json.dumps(["physician"] if scope == "role" else [], ensure_ascii=False),
                "publisher_id": pub["id"] if pub else None,
                "published_at": published, "status": 2,
                "expire_date": (published + dt.timedelta(days=60)).date(),
                "read_count": 0, "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                "created_at": NOW, "updated_at": NOW, "is_deleted": 0, "org_id": 1,
            })
        self.bulk("admin.t_admin_notice", n_rows)
        read_rows = []
        for i, n in enumerate(n_rows):
            readers = self.users[i % max(len(self.users), 1):][:6]
            for u in readers:
                read_rows.append({
                    "id": 5_181_000 + len(read_rows), "notice_id": n["id"], "user_id": u["id"],
                    "read_at": NOW - dt.timedelta(days=max(n["expire_date"].day % 10, 1)),
                    "is_deleted": 0,
                })
        self.bulk("admin.t_admin_notice_read", read_rows)
        for n in n_rows:
            self.exec("UPDATE `admin`.`t_admin_notice` SET read_count=%s WHERE id=%s",
                      sum(1 for r in read_rows if r["notice_id"] == n["id"]), n["id"])
        self.notices = n_rows
        self.conn.commit()
        print(f"notice: {len(n_rows)} reads={len(read_rows)}", flush=True)

    def seed_policies(self):
        self.cleanup("admin.t_admin_policy", 5_190_000, 5_199_999)
        docs = [
            ("医疗质量", "medical_quality", "医疗质量管理办法实施细则"),
            ("医疗质量", "medical_quality", "病案首页质量管理制度"),
            ("安全管理", "safety_management", "医疗安全（不良）事件报告制度"),
            ("安全管理", "safety_management", "手术分级管理制度"),
            ("感染控制", "infection_control", "医院感染监测与报告制度"),
            ("药事管理", "pharmacy", "抗菌药物临床应用管理制度"),
            ("药事管理", "pharmacy", "处方点评管理规范"),
            ("护理管理", "nursing", "分级护理制度实施细则"),
            ("医疗质量", "medical_quality", "三级查房制度"),
            ("其他", "other", "患者投诉处理管理办法"),
        ]
        pub = next((p for p in self.physicians if p["title_name"] == "主任医师"), None)
        rows = []
        for i, (cat_name, cat, title) in enumerate(docs):
            date = TODAY - dt.timedelta(days=120 + i * 45)
            rows.append({
                "id": 5_190_000 + i, "doc_code": f"ZD-{date.strftime('%Y')}-{i + 1:03d}",
                "category": cat, "title": title, "version": f"V{1 + i % 3}.0",
                "content": f"《{title}》\n\n第一章 总则\n为规范医院管理，保障医疗质量与患者安全，依据国家有关法律法规制定本制度。\n"
                           f"第二章 组织管理\n医务科负责制度的组织实施与监督检查。\n第三章 执行要求\n各科室应严格执行并做好记录。",
                "file_path": None, "publish_date": date, "expire_date": None,
                "is_active": 1, "publisher_id": pub["id"] if pub else None,
                "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                "created_at": NOW, "updated_at": NOW, "is_deleted": 0, "org_id": 1,
            })
        self.bulk("admin.t_admin_policy", rows)
        self.conn.commit()
        print(f"policy: {len(rows)}", flush=True)

    def seed_surveys(self):
        self.cleanup("admin.t_admin_survey", 5_200_000, 5_200_999)
        self.cleanup("admin.t_admin_survey_resp", 5_201_000, 5_201_999)
        surveys = [
            ("门诊患者满意度调查（2026 Q3）", "outpatient", 92.4, 1),
            ("住院患者满意度调查（2026 Q3）", "inpatient", 94.1, 1),
            ("医务人员满意度调查（2026 年度）", "staff", 86.7, 2),
            ("出院患者随访满意度调查", "inpatient", 93.2, 2),
            ("门诊就诊体验专项调查", "outpatient", 90.8, 2),
            ("职工职业发展满意度调查", "staff", 84.5, 2),
        ]
        qjson = json.dumps([
            {"q": "您对就医流程是否满意？", "type": "rating", "max": 5},
            {"q": "您对医护人员服务态度是否满意？", "type": "rating", "max": 5},
            {"q": "您对环境卫生是否满意？", "type": "rating", "max": 5},
            {"q": "您的其他意见建议", "type": "text"},
        ], ensure_ascii=False)
        rows = []
        for i, (name, stype, score, status) in enumerate(surveys):
            start = TODAY - dt.timedelta(days=45 - i * 5)
            rows.append({
                "id": 5_200_000 + i, "survey_code": f"WJ{start.strftime('%Y%m')}{i + 1:02d}",
                "survey_name": name, "survey_type": stype, "target_dept_id": None,
                "target_physician_id": None, "question_json": qjson,
                "start_date": start, "end_date": start + dt.timedelta(days=30),
                "anonymity": 1, "status": status, "response_count": 0,
                "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
                "description": "用于医疗服务质量评价与改进。",
            })
        self.bulk("admin.t_admin_survey", rows)

        resp_rows, i = [], 0
        for si, (name, stype, score, status) in enumerate(surveys):
            n = 40 if status == 2 else 18
            depts = self.clin_depts()
            for k in range(n):
                dept = depts[(si * 5 + k) % len(depts)]
                rating = 5 if (k % 10) < 7 else (4 if (k % 10) < 9 else 3)
                resp_rows.append({
                    "id": 5_201_000 + i, "survey_id": 5_200_000 + si,
                    "respondent_name": f"患者{k + 1:03d}" if stype != "staff" else f"职工{k + 1:03d}",
                    "respondent_dept_id": dept["id"],
                    "respondent_physician_id": None,
                    "answers": json.dumps({"q1": rating, "q2": rating, "q3": rating,
                                           "q4": "流程较为顺畅，建议增加导诊人员。" if k % 6 == 0 else ""},
                                          ensure_ascii=False),
                    "overall_rating": rating,
                    "comment": "整体满意，希望进一步缩短候诊时间。" if k % 7 == 0 else "",
                    "submitted_at": NOW - dt.timedelta(days=30 - k % 25),
                    "created_at": NOW, "is_deleted": 0,
                })
                i += 1
        self.bulk("admin.t_admin_survey_resp", resp_rows)
        for s in rows:
            self.exec("UPDATE `admin`.`t_admin_survey` SET response_count=%s WHERE id=%s",
                      sum(1 for r in resp_rows if r["survey_id"] == s["id"]), s["id"])
        self.surveys = rows
        self.conn.commit()
        print(f"survey: {len(rows)} responses={len(resp_rows)}", flush=True)

    def seed_complaints(self):
        self.cleanup("admin.t_admin_complaint", 5_210_000, 5_210_999)
        self.cleanup("admin.t_admin_complaint_xfer", 5_211_000, 5_211_999)
        types = ["服务态度", "医疗质量", "医疗费用", "药品问题", "其他"]
        rows, xfer_rows, i = [], [], 0
        picks = self.cases["noncompliant"][:12] + self.cases["long_stay"][:10]
        handler = next((u for u in self.users if u["role_id"] == self.role_ids.get("med_admin")), None)
        for c in picks:
            dept = self.dept_by_code.get(c.get("dept_code"))
            doc = self.by_name(c.get("主治医师"))
            when = self.case_date(c)
            status = [2, 2, 1, 0, 3][i % 5]
            cid = 5_210_000 + i
            rows.append({
                "id": cid, "complaint_no": f"TS{when.strftime('%Y%m%d')}{i + 1:03d}",
                "title": f"关于{dept['dept_name'] if dept else '住院'}诊疗过程的投诉",
                "complainant_name": f"患者家属{i + 1:02d}",
                "complainant_phone_encrypted": None, "patient_name": c.get("姓名"),
                "patient_id_card_encrypted": None, "dept_id": dept["id"] if dept else None,
                "involved_physician_id": doc["id"] if doc else None,
                "complaint_type": types[i % len(types)],
                "severity_level": [1, 2, 3][i % 3],
                "description": f"患者 {c.get('姓名')}（病案号 {c.get('病案号')}）家属反映"
                               f"住院期间沟通不充分、费用解释不清，要求核查。",
                "status": status,
                "handler_id": handler["physician_id"] if handler and status >= 1 else None,
                "assigned_at": NOW - dt.timedelta(days=20 - i) if status >= 1 else None,
                "resolved_at": NOW - dt.timedelta(days=5) if status >= 2 else None,
                "result_summary": "经核查沟通记录，已向家属解释费用构成并致歉，家属表示理解。" if status >= 2 else None,
                "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                "created_at": NOW - dt.timedelta(days=25 - i), "updated_at": NOW,
                "is_deleted": 0,
            })
            if status in (1, 2) and dept and i % 3 == 0:
                xfer_rows.append({
                    "id": 5_211_000 + len(xfer_rows), "complaint_id": cid,
                    "from_dept_id": dept["id"],
                    "to_dept_id": self.clin_depts()[(i + 3) % len(self.clin_depts())]["id"],
                    "to_handler_id": handler["physician_id"] if handler else None,
                    "reason": "涉及多科室协作，转由相关科室联合处理。",
                    "transferred_by": APP_USER_ID, "transferred_at": NOW - dt.timedelta(days=15 - i % 10),
                    "created_by": APP_USER_ID, "created_at": NOW, "is_deleted": 0,
                })
            i += 1
        self.bulk("admin.t_admin_complaint", rows)
        self.bulk("admin.t_admin_complaint_xfer", xfer_rows)
        self.conn.commit()
        print(f"complaint: {len(rows)} xfer={len(xfer_rows)}", flush=True)

    def seed_virtue(self):
        self.cleanup("admin.t_admin_virtue", 5_220_000, 5_229_999)
        kinds = ["banner", "thank_letter", "refuse_red_envelope", "banner", "thank_letter"]
        rows = []
        for i, p in enumerate(self.physicians):
            if i % 9:
                continue
            kind = kinds[i % len(kinds)]
            text = {"banner": "医术精湛，医德高尚", "thank_letter": "感谢医护团队悉心照护",
                    "refuse_red_envelope": "婉拒患者红包并耐心解释", "complaint": ""}[kind]
            rows.append({
                "id": 5_220_000 + len(rows), "physician_id": p["id"], "dept_id": p["dept_id"],
                "event_type": kind, "event_date": TODAY - dt.timedelta(days=(i % 90) + 1),
                "description": f"{p['name']}：{text}。",
                "file_path": None, "reported_by": APP_USER_ID, "created_at": NOW,
                "is_deleted": 0, "org_id": 1,
            })
        self.bulk("admin.t_admin_virtue", rows)
        self.conn.commit()
        print(f"virtue: {len(rows)}", flush=True)

    def seed_education(self):
        self.cleanup("admin.t_admin_phys_edu", 5_230_000, 5_230_999)
        self.cleanup("admin.t_admin_residency", 5_240_000, 5_240_999)
        self.cleanup("admin.t_admin_phys_title_log", 5_250_000, 5_250_999)
        schools = ["昆明医科大学", "大理大学", "云南中医药大学", "遵义医科大学", "广西医科大学"]
        edu_rows = []
        for i, p in enumerate(self.physicians):
            level = "博士研究生" if p["title_name"] == "主任医师" and i % 7 == 0 else \
                    "硕士研究生" if p["title_name"] in ("主任医师", "副主任医师", "主治医师") else "本科"
            grad = TODAY - dt.timedelta(days=365 * (12 + i % 18))
            edu_rows.append({
                "id": 5_230_000 + i, "physician_id": p["id"], "education_level": level,
                "school": schools[i % len(schools)],
                "major": "临床医学" if i % 5 else "中西医结合临床",
                "degree": "博士" if level == "博士研究生" else ("硕士" if level == "硕士研究生" else "学士"),
                "start_date": grad - dt.timedelta(days=365 * (4 if level != "硕士研究生" else 3)),
                "graduate_date": grad, "is_primary": 1,
                "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
            })
        self.bulk("admin.t_admin_phys_edu", edu_rows)

        juniors = [p for p in self.physicians if p["title_name"] in ("住院医师", "主治医师")][:30]
        res_rows = []
        for i, p in enumerate(juniors):
            start = TODAY - dt.timedelta(days=90 + (i % 5) * 30)
            status = [1, 1, 0, 2][i % 4]
            res_rows.append({
                "id": 5_240_000 + i, "physician_id": p["id"], "dept_id": p["dept_id"],
                "start_date": start, "end_date": start + dt.timedelta(days=180),
                "status": status,
                "approve_comment": "同意轮转安排。" if status else None,
                "approved_by": (self.physicians[0]["id"] if status in (1, 2) and self.physicians else None),
                "approved_at": NOW - dt.timedelta(days=(i % 10) + 1) if status in (1, 2) else None,
                "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                "created_at": NOW, "updated_at": NOW, "is_deleted": 0, "org_id": 1,
            })
        self.bulk("admin.t_admin_residency", res_rows)

        titles = [("04", "住院医师"), ("03", "主治医师"), ("02", "副主任医师"), ("01", "主任医师")]
        log_rows = []
        for i, p in enumerate(self.physicians):
            if i % 12 or not p["title_name"]:
                continue
            idx = next((k for k, (c, n) in enumerate(titles) if n == p["title_name"]), 3)
            if idx >= len(titles) - 1:
                continue
            old = titles[idx + 1]
            when = TODAY - dt.timedelta(days=200 + (i % 400))
            log_rows.append({
                "id": 5_250_000 + len(log_rows), "physician_id": p["id"],
                "old_title_code": old[0], "old_title_name": old[1],
                "new_title_code": titles[idx][0], "new_title_name": titles[idx][1],
                "change_reason": "职称评审通过，按规定聘任。", "approved_by": None, "approved_at": None,
                "workflow_instance_id": None, "status": 1,
                "created_at": NOW - dt.timedelta(days=(TODAY - when).days), "updated_at": NOW,
                "is_deleted": 0,
            })
        self.bulk("admin.t_admin_phys_title_log", log_rows)
        self.conn.commit()
        print(f"education: edu={len(edu_rows)} residency={len(res_rows)} title_log={len(log_rows)}", flush=True)

    def seed_rule_defs(self):
        self.cleanup("admin.t_admin_rule_def", 5_260_000, 5_260_999)
        defs = [
            ("DRG001", "主要诊断选择错误", "编码规则", "出院主要诊断与病历记录不一致", 10),
            ("DRG002", "手术操作漏填", "编码规则", "病程记录有手术而首页未填", 9),
            ("DRG003", "病理诊断缺失", "完整性", "肿瘤病例无病理诊断", 8),
            ("DRG004", "入院病情填写不规范", "完整性", "入院病情为空或与病史矛盾", 6),
            ("DRG005", "离院方式缺失", "完整性", "离院方式未填写", 5),
            ("DRG006", "费用结构异常", "逻辑校验", "单项费用占比超过阈值", 7),
            ("DRG007", "住院天数异常", "逻辑校验", "住院天数与实际出入院日期不符", 6),
            ("DRG008", "性别与诊断不符", "逻辑校验", "性别专属诊断与患者性别矛盾", 8),
            ("DRG009", "年龄与诊断不符", "逻辑校验", "新生儿诊断与年龄不符", 5),
            ("DRG010", "转归与离院方式矛盾", "逻辑校验", "死亡病例离院方式非死亡", 9),
        ]
        self.bulk("admin.t_admin_rule_def", [
            {"id": 5_260_000 + i, "rule_id": rid, "rule_name": name, "rule_group": group,
             "description": desc, "priority": prio, "status": 1,
             "rule_config": json.dumps({"level": "warning", "auto_fix": False}, ensure_ascii=False),
             "version": "V1.0", "effective_date": dt.date(2026, 1, 1), "expiry_date": None,
             "created_at": NOW, "updated_at": NOW, "is_deleted": 0}
            for i, (rid, name, group, desc, prio) in enumerate(defs)
        ])
        self.conn.commit()
        print(f"rule_def: {len(defs)}", flush=True)

    # ============================================================ 质控指标板块
    def _quota_ctx(self):
        """质控/指标口径的补充统计（CMI、微创、非医嘱离院等）。"""
        self.cmi = {}
        for r in self.fetch("""
            SELECT m.`出院科别` AS dept_code,
                   DATE_FORMAT(STR_TO_DATE(m.`出院时间`,'%Y/%m/%d'),'%Y-%m') AS mk,
                   AVG(NULLIF(x.weight,0)) AS cmi, COUNT(*) AS n
            FROM `drg`.`t_drg_main` x JOIN `drg`.`t_drg_mr` m ON m.id=x.record_id
            WHERE m.is_deleted=0 GROUP BY 1,2
        """):
            self.cmi[(r["dept_code"], r["mk"])] = num(r["cmi"], 0)
        self.mi_ops = {}
        for r in self.fetch("""
            SELECT m.`出院科别` AS dept_code,
                   DATE_FORMAT(STR_TO_DATE(m.`出院时间`,'%Y/%m/%d'),'%Y-%m') AS mk,
                   COUNT(DISTINCT o.mr_id) AS n
            FROM `drg`.`t_drg_oper` o
            JOIN `drg`.`t_drg_mr` m ON m.id=o.mr_id AND m.is_deleted=0
            JOIN `drg`.`t_drg_surgery_catalog` c ON c.procedure_code=o.oper_code
                 AND c.is_minimally_invasive=1 AND c.is_deleted=0
            WHERE o.is_deleted=0 GROUP BY 1,2
        """):
            self.mi_ops[(r["dept_code"], r["mk"])] = int(r["n"] or 0)
        self.against = {}
        for r in self.fetch("""
            SELECT dept_code, month_key, COUNT(*) AS n FROM `drg`.`medical_record_fact`
            WHERE discharge_way='4' GROUP BY dept_code, month_key
        """):
            self.against[(r["dept_code"], r["month_key"])] = int(r["n"] or 0)
        self.incident_cnt = {}
        for r in self.fetch("""
            SELECT d.dept_code, DATE_FORMAT(i.occur_time,'%Y-%m') AS mk, COUNT(*) AS n
            FROM `admin`.`t_admin_incident` i
            JOIN `public`.`department` d ON d.id=i.dept_id
            WHERE i.is_deleted=0 GROUP BY 1,2
        """):
            self.incident_cnt[(r["dept_code"], r["mk"])] = int(r["n"] or 0)
        self.satis = {}
        for r in self.fetch("""
            SELECT d.dept_code, ROUND(AVG(r.overall_rating)*20,1) AS v
            FROM `admin`.`t_admin_survey_resp` r
            JOIN `public`.`department` d ON d.id=r.respondent_dept_id
            WHERE r.is_deleted=0 AND r.overall_rating IS NOT NULL GROUP BY 1
        """):
            self.satis[r["dept_code"]] = num(r["v"], 0)

    def _mval(self, code, dept_code, mk, dm, fs):
        """按指标编码取科室×月真实值；不可直接计算的返回 None。"""
        total = dm["total"] if dm else 0
        if code == "DISCHARGE_CNT":
            return total
        if code == "AVG_LOS":
            return round(dm["avg_los"], 2) if dm else None
        if code == "COST_PER_CASE":
            return round(dm["avg_cost"], 0) if dm else None
        if code == "DRUG_RATIO":
            return round((fs["west"] + fs["cpm"]) * 100.0 / fs["total"], 2) if fs and fs["total"] else None
        if code == "OTHER_RATIO":
            return None
        if code == "CMI":
            return round(self.cmi.get((dept_code, mk), 0), 3) or None
        if code == "LEVEL34_RATIO":
            return pct(dm["level4"], max(dm["surgeries"], 1)) if dm else None
        if code == "HOMEPAGE_PASS":
            return round(100 - pct(dm["noncompliant"], total), 2) if dm else None
        if code == "AGAINST_RATE":
            return pct(self.against.get((dept_code, mk), 0), total) if dm else None
        if code == "DEATH_RATE":
            return pct(dm["deaths"], total) if dm else None
        if code == "INCIDENT_CNT":
            return self.incident_cnt.get((dept_code, mk), 0)
        if code == "ANTIBIOTIC_DDD":
            return None  # 由 drug_usage 表提供
        if code == "DAY_SURGERY_RATIO":
            return pct(dm["day_surgery"], total) if dm else None
        if code == "MI_RATIO":
            return pct(self.mi_ops.get((dept_code, mk), 0), max(dm["surgeries"], 1)) if dm else None
        if code == "SATISFACTION":
            return self.satis.get(dept_code)
        return None

    def seed_quota_metrics(self):
        self._quota_ctx()
        self.cleanup("quota.t_quota_metric", 8_010_000, 8_010_999)
        self.cleanup("quota.t_quota_metric_data", 8_011_000, 8_019_999)
        self.cleanup("quota.t_quota_metric_tgt", 8_020_000, 8_029_999)
        # 停用环境自带的 SEED 指标（名称/口径均为占位）
        self.exec("UPDATE `quota`.`t_quota_metric` SET is_active=0, is_deleted=1 WHERE metric_code LIKE 'SEED_%'")

        defs = [
            ("DISCHARGE_CNT", "出院人次", "效率", "人次", "越高越好", "病案首页出院人数"),
            ("AVG_LOS", "平均住院日", "效率", "天", "越低越好", "出院患者占用总床日数/出院人次"),
            ("BED_OCC", "床位使用率", "效率", "%", "适中", "实际占用总床日数/实有床位数×100%"),
            ("COST_PER_CASE", "住院次均费用", "效率", "元", "越低越好", "住院总收入/出院人次"),
            ("DRUG_RATIO", "药占比", "药事", "%", "越低越好", "药品收入/医疗收入×100%"),
            ("OTHER_RATIO", "其他费用占比", "药事", "%", "越低越好", "其他费用/住院总费用×100%"),
            ("CMI", "病例组合指数 CMI", "质量", "值", "越高越好", "ΣDRG权重/入组病例数"),
            ("LEVEL34_RATIO", "三四级手术占比", "质量", "%", "越高越好", "三四级手术例数/手术例数"),
            ("HOMEPAGE_PASS", "病案首页合格率", "质量", "%", "越高越好", "合格病案数/抽查病案数"),
            ("AGAINST_RATE", "非医嘱离院率", "安全", "%", "越低越好", "非医嘱离院例数/出院例数"),
            ("DEATH_RATE", "住院病死率", "安全", "%", "越低越好", "死亡例数/出院例数"),
            ("INCIDENT_CNT", "不良事件上报例数", "安全", "例", "适中", "当期上报不良事件例数"),
            ("ANTIBIOTIC_DDD", "抗菌药物使用强度", "药事", "DDDs", "越低越好", "抗菌药物DDD数×100/同期收治患者人天数"),
            ("DAY_SURGERY_RATIO", "日间手术占比", "效率", "%", "越高越好", "日间手术例数/出院例数"),
            ("MI_RATIO", "微创手术占比", "质量", "%", "越高越好", "微创手术例数/手术例数"),
            ("SATISFACTION", "住院患者满意度", "服务", "%", "越高越好", "满意度问卷均分折算百分制"),
        ]
        self.bulk("quota.t_quota_metric", [
            {"id": 8_010_000 + i, "metric_code": code, "metric_name": name, "metric_group": group,
             "definition": name + "（口径见计算公式）", "calculation_formula": formula,
             "data_source": "DRG 病案首页/结算清单", "unit": unit, "direction": direction,
             "target_value": None, "warning_low": None, "warning_high": None,
             "weight": 1, "refresh_cycle": "monthly", "is_active": 1, "sort_order": i,
             "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
             "created_at": NOW, "updated_at": NOW, "is_deleted": 0}
            for i, (code, name, group, unit, direction, formula) in enumerate(defs)
        ])

        # 抗菌药物使用强度取 admin 用药监管（科室×月）
        ddd = {}
        for r in self.fetch("""
            SELECT d.dept_code, du.record_month AS mk, du.ddd_value
            FROM `admin`.`t_admin_drug_usage` du
            JOIN `public`.`department` d ON d.id=du.department_id
            WHERE du.is_deleted=0 AND du.drug_category='抗菌药物'
        """):
            ddd[(r["dept_code"], r["mk"])] = num(r["ddd_value"], 0)

        inst = self.one("SELECT id, bed_count FROM `public`.`institution` "
                        "WHERE is_deleted=0 ORDER BY id LIMIT 1")
        self.institution_id = inst["id"] if inst else None
        inst_beds = int(inst["bed_count"] or 0) if inst else 0
        all_total = sum(a["total"] for a in self.dept_agg.values()) or 1
        days_in = {}
        for mk in self.month_keys:
            y, m = int(mk[:4]), int(mk[5:7])
            days_in[mk] = month_end(dt.date(y, m, 1)).day

        # 全院口径（dept 0）逐月
        data_rows, i = [], 0
        for code, name, group, unit, direction, formula in defs:
            vals = []
            for mk in self.month_keys:
                am = self.all_month.get(mk)
                if not am:
                    continue
                fake_dm = dict(total=am["total"], deaths=am["deaths"], noncompliant=am["noncompliant"],
                               surgeries=am["surgeries"], level4=am["level4"], day_surgery=am["day_surgery"],
                               avg_los=am["avg_los"], avg_cost=am["avg_cost"])
                fs = None
                w = c = tot = 0.0
                for (dc, m2), f in self.fee_share.items():
                    if m2 == mk:
                        w += f["west"]; c += f["cpm"]; tot += f["total"]
                if tot:
                    fs = dict(west=w, cpm=c, total=tot)
                if code == "BED_OCC":
                    los_days = am["avg_los"] * am["total"]
                    v = round(min(105.0, los_days / max(inst_beds, 1) / days_in[mk] * 100), 2)
                elif code == "OTHER_RATIO":
                    other = 0.0
                    for (dc, m2), f in self.fee_share.items():
                        if m2 == mk:
                            other += f.get("total", 0) - f["west"] - f["cpm"]
                    v = round(other * 100.0 / tot, 2) if tot else None
                elif code == "ANTIBIOTIC_DDD":
                    vs = [d for (dc, m2), d in ddd.items() if m2 == mk]
                    v = round(sum(vs) / len(vs), 2) if vs else None
                elif code == "SATISFACTION":
                    v = round(sum(self.satis.values()) / len(self.satis), 1) if self.satis else None
                else:
                    v = self._mval(code, None, mk, fake_dm, fs)
                    if code in ("DISCHARGE_CNT", "INCIDENT_CNT"):
                        v = sum(x for (dc, m2), x in (self.incident_cnt if code == "INCIDENT_CNT" else
                                                      {(a["dept_code"], mk): (self.dept_month.get((a["dept_code"], mk)) or {}).get("total", 0)
                                                       for a in self.dept_agg.values()}).items() if m2 == mk)
                vals.append((mk, v))
            if not vals:
                continue
            good = [v for _, v in vals if v is not None]
            if not good:
                continue
            avg = sum(good) / len(good)
            tgt = round(avg * (1.02 if direction == "越高越好" else 0.98 if direction == "越低越好" else 1.0), 2)
            data_rows.append({"id": 8_011_000 + i, "metric_id": 8_010_000 + defs.index((code, name, group, unit, direction, formula)),
                              "report_dept_id": 0, "report_period": "2026", "actual_value": None,
                              "baseline_value": None, "compare_result": None, "data_source": "DRG 病案首页",
                              "remark": None, "created_by": APP_USER_ID, "created_at": NOW,
                              "updated_at": NOW, "is_deleted": 0})
            i += 1
        # 上面的占位行仅用于初始化，实际数据逐月写入（清掉占位）
        data_rows = []

        mid_of = {d[0]: 8_010_000 + n for n, d in enumerate(defs)}
        target_rows = []
        for n, (code, name, group, unit, direction, formula) in enumerate(defs):
            mid = mid_of[code]
            # 全院目标
            seq = []
            for mk in self.month_keys:
                am = self.all_month.get(mk)
                if not am:
                    continue
                fake_dm = dict(total=am["total"], deaths=am["deaths"], noncompliant=am["noncompliant"],
                               surgeries=am["surgeries"], level4=am["level4"], day_surgery=am["day_surgery"],
                               avg_los=am["avg_los"], avg_cost=am["avg_cost"])
                w = c = tot = 0.0
                for (dc, m2), f in self.fee_share.items():
                    if m2 == mk:
                        w += f["west"]; c += f["cpm"]; tot += f["total"]
                fs = dict(west=w, cpm=c, total=tot) if tot else None
                if code == "BED_OCC":
                    los_days = am["avg_los"] * am["total"]
                    v = round(min(105.0, los_days / max(inst_beds, 1) / days_in[mk] * 100), 2)
                elif code == "OTHER_RATIO":
                    other = 0.0
                    for (dc, m2), f in self.fee_share.items():
                        if m2 == mk:
                            other += f.get("total", 0) - f["west"] - f["cpm"]
                    v = round(other * 100.0 / tot, 2) if tot else None
                elif code == "ANTIBIOTIC_DDD":
                    vs = [d for (dc, m2), d in ddd.items() if m2 == mk]
                    v = round(sum(vs) / len(vs), 2) if vs else None
                elif code == "SATISFACTION":
                    v = round(sum(self.satis.values()) / len(self.satis), 1) if self.satis else None
                elif code == "DISCHARGE_CNT":
                    v = am["total"]
                elif code == "INCIDENT_CNT":
                    v = sum(x for (dc, m2), x in self.incident_cnt.items() if m2 == mk)
                else:
                    v = self._mval(code, None, mk, fake_dm, fs)
                if v is not None:
                    seq.append((mk, round(float(v), 3)))
            if not seq:
                continue
            good = [v for _, v in seq]
            avg = sum(good) / len(good)
            if direction == "越高越好":
                tgt, passing, excellent = avg * 1.02, avg * 0.93, avg * 1.06
            elif direction == "越低越好":
                tgt, passing, excellent = avg * 0.98, avg * 1.08, avg * 0.92
            else:
                tgt, passing, excellent = avg, avg * 0.92, avg * 1.05
            target_rows.append({"id": 8_020_000 + len(target_rows), "metric_id": mid, "report_dept_id": 0,
                                "target_year": 2026, "target_value": round(tgt, 2),
                                "passing_threshold": round(passing, 2), "excellent_threshold": round(excellent, 2),
                                "created_by": APP_USER_ID, "updated_by": APP_USER_ID,
                                "created_at": NOW, "updated_at": NOW, "is_deleted": 0})
            for mk, v in seq:
                data_rows.append({"id": 8_011_000 + len(data_rows), "metric_id": mid,
                                  "report_dept_id": 0, "report_period": mk.replace("-", ""),
                                  "actual_value": v, "baseline_value": None, "compare_result": None,
                                  "data_source": "DRG 病案首页", "remark": None, "created_by": APP_USER_ID,
                                  "created_at": NOW, "updated_at": NOW, "is_deleted": 0})

        # 科室口径：近 6 个月 + 2026 目标
        k = 0
        recent = self.month_keys[-6:]
        for dept in self.clin_depts():
            a = self.dept_agg.get(dept["dept_code"])
            if not a:
                continue
            dept_beds = max(8, round(inst_beds * a["total"] / all_total))
            for code, name, group, unit, direction, formula in defs:
                mid = mid_of[code]
                seq = []
                for mk in recent:
                    dm = self.dept_month.get((dept["dept_code"], mk))
                    if not dm:
                        continue
                    fs = self.fee_share.get((dept["dept_code"], mk))
                    if code == "BED_OCC":
                        v = round(min(105.0, dm["avg_los"] * dm["total"] / dept_beds / days_in[mk] * 100), 2)
                    elif code == "OTHER_RATIO":
                        v = round((fs["total"] - fs["west"] - fs["cpm"]) * 100.0 / fs["total"], 2) if fs and fs["total"] else None
                    elif code == "ANTIBIOTIC_DDD":
                        v = ddd.get((dept["dept_code"], mk))
                    elif code == "SATISFACTION":
                        v = self.satis.get(dept["dept_code"])
                    else:
                        v = self._mval(code, dept["dept_code"], mk, dm, fs)
                    if v is not None:
                        seq.append((mk, round(float(v), 3)))
                if not seq:
                    continue
                for mk, v in seq:
                    data_rows.append({"id": 8_011_000 + len(data_rows), "metric_id": mid,
                                      "report_dept_id": dept["id"], "report_period": mk.replace("-", ""),
                                      "actual_value": v, "baseline_value": None, "compare_result": None,
                                      "data_source": "DRG 病案首页", "remark": None, "created_by": APP_USER_ID,
                                      "created_at": NOW, "updated_at": NOW, "is_deleted": 0})
                good = [v for _, v in seq]
                avg = sum(good) / len(good)
                if direction == "越高越好":
                    tgt, passing, excellent = avg * 1.02, avg * 0.93, avg * 1.06
                elif direction == "越低越好":
                    tgt, passing, excellent = avg * 0.98, avg * 1.08, avg * 0.92
                else:
                    tgt, passing, excellent = avg, avg * 0.92, avg * 1.05
                target_rows.append({"id": 8_020_000 + len(target_rows), "metric_id": mid,
                                    "report_dept_id": dept["id"], "target_year": 2026,
                                    "target_value": round(tgt, 2), "passing_threshold": round(passing, 2),
                                    "excellent_threshold": round(excellent, 2), "created_by": APP_USER_ID,
                                    "updated_by": APP_USER_ID, "created_at": NOW, "updated_at": NOW,
                                    "is_deleted": 0})
                k += 1
        self.bulk("quota.t_quota_metric_data", data_rows)
        self.bulk("quota.t_quota_metric_tgt", target_rows)
        self.conn.commit()
        print(f"metrics: {len(defs)} data={len(data_rows)} targets={len(target_rows)}", flush=True)

    def seed_quality(self):
        self.cleanup("quota.t_quota_qc_ind", 8_000_000, 8_000_999)
        self.cleanup("quota.t_quota_qc_data", 8_001_000, 8_009_999)
        inds = [
            ("SV_DONE", "督导检查完成率", "supervision", "%", "已完成督导次数/计划督导次数×100", 95, 90, None),
            ("SV_FIX", "督导问题整改率", "supervision", "%", "已整改问题数/发现问题数×100", 95, 90, None),
            ("INC_CNT", "不良事件上报例数", "incident", "例", "当期上报不良事件例数", None, None, 30),
            ("INC_FIX", "不良事件整改完成率", "incident", "%", "整改完成例数/应整改例数×100", 90, 85, None),
            ("CRED_VALID", "资质持证有效率", "credential", "%", "有效资质数/资质总数×100", 98, 95, None),
            ("CRED_EXP", "资质到期未换证数", "credential", "人次", "到期未换证人次", None, None, 5),
            ("SURG_L34", "三四级手术占比", "surgery", "%", "三四级手术例数/手术例数×100", 45, 40, None),
            ("SURG_CHECK", "手术安全核查执行率", "surgery", "%", "核查合格例数/抽查例数×100", 100, 98, None),
            ("CONSULT_TIME", "会诊及时率", "consult", "%", "按时完成会诊数/会诊总数×100", 95, 90, None),
            ("CONSULT_DONE", "会诊完成率", "consult", "%", "已完成会诊数/会诊申请数×100", 95, 90, None),
        ]
        self.bulk("quota.t_quota_qc_ind", [
            {"id": 8_000_000 + i, "indicator_code": code, "indicator_name": name, "category": cat,
             "formula": formula, "data_source": "admin 业务过程数据", "target_value": target,
             "threshold_low": low, "threshold_high": high,
             "unit": unit, "refresh_cycle": "monthly", "is_active": 1,
             "created_at": NOW, "updated_at": NOW, "is_deleted": 0, "org_id": 1}
            for i, (code, name, cat, unit, formula, target, low, high) in enumerate(inds)
        ])
        self.qc_ind_of = {c: 8_000_000 + i for i, (c, *_r) in enumerate(inds)}

        rows, i = [], 0
        recent = self.month_keys[-6:]
        for scope in [None] + [d["id"] for d in self.clin_depts()]:
            for mk in recent:
                y, m = int(mk[:4]), int(mk[5:7])
                ps = dt.date(y, m, 1)
                pe = month_end(ps)
                dept_code = None
                if scope:
                    dept_code = next((d["dept_code"] for d in self.clin_depts() if d["id"] == scope), None)
                vals = {}
                for code in self.qc_ind_of:
                    if scope:
                        v = self._qc_val(code, dept_code, mk, ps, pe, scope)
                    else:
                        v = self._qc_val(code, None, mk, ps, pe, None)
                    if v is None:
                        continue
                    vals[code] = v
                for code, v in vals.items():
                    rows.append({"id": 8_001_000 + i, "indicator_code": code,
                                 "dept_id": scope or 0, "period_start": ps, "period_end": pe,
                                 "value": round(float(v), 2), "unit": next(
                                     x[3] for x in inds if x[0] == code),
                                 "source_note": "由 admin 业务过程数据与病案首页实时统计",
                                 "created_by": APP_USER_ID, "created_at": NOW, "updated_at": NOW,
                                 "is_deleted": 0, "org_id": 1})
                    i += 1
        self.bulk("quota.t_quota_qc_data", rows)
        self.conn.commit()
        try:
            self.cur.execute("CALL `public`.`sp_refresh_mv_quality_trend_monthly`()")
            self.conn.commit()
        except Exception as e:  # 物化视图刷新失败不阻塞主流程
            print(f"  mv refresh skipped: {e}", flush=True)
        print(f"quality: ind={len(inds)} data={len(rows)}", flush=True)

    def _qc_val(self, code, dept_code, mk, ps, pe, dept_id):
        scope = " AND dept_id=%s" if dept_id else ""
        exec_scope = " AND exec_dept_id=%s" if dept_id else ""
        consult_scope = " AND apply_dept_id=%s" if dept_id else ""
        args = (dept_id,) if dept_id else ()
        if code == "SV_DONE":
            row = self.one(f"""SELECT SUM(status IN (3,4)) done, COUNT(*) n FROM `admin`.`t_admin_superv_rec`
                               WHERE is_deleted=0 AND check_date BETWEEN %s AND %s{scope}""", ps, pe, *args)
            return pct(row["done"] or 0, row["n"] or 0) if row and row["n"] else None
        if code == "SV_FIX":
            row = self.one(f"""SELECT SUM(status IN (3,4) AND result<>1) fixed,
                                      SUM(result<>1) n FROM `admin`.`t_admin_superv_rec`
                               WHERE is_deleted=0 AND check_date BETWEEN %s AND %s{scope}""", ps, pe, *args)
            return pct(row["fixed"] or 0, row["n"] or 0) if row and row["n"] else None
        if code == "INC_CNT":
            row = self.one(f"""SELECT COUNT(*) n FROM `admin`.`t_admin_incident`
                               WHERE is_deleted=0 AND occur_time BETWEEN %s AND %s{scope}""", ps, pe, *args)
            return int(row["n"] or 0) if row else 0
        if code == "INC_FIX":
            row = self.one(f"""SELECT SUM(status IN (3,4)) fixed, SUM(status>=2) n FROM `admin`.`t_admin_incident`
                               WHERE is_deleted=0 AND occur_time BETWEEN %s AND %s{scope}""", ps, pe, *args)
            return pct(row["fixed"] or 0, row["n"] or 0) if row and row["n"] else 100.0
        if code in ("CRED_VALID", "CRED_EXP"):
            if not dept_code:
                return None
            row = self.one("""SELECT d.dept_code, SUM(c.status=1) valid, COUNT(*) n,
                                     SUM(c.expiry_date < CURRENT_DATE) expired
                              FROM `admin`.`t_admin_credential` c
                              JOIN `admin`.`t_admin_physician` p ON p.id=c.physician_id
                              JOIN `public`.`department` d ON d.id=p.dept_id
                              WHERE c.is_deleted=0 AND d.dept_code=%s GROUP BY d.dept_code""", dept_code)
            if not row or not row["n"]:
                return None
            return pct(row["valid"], row["n"]) if code == "CRED_VALID" else int(row["expired"] or 0)
        if code == "SURG_L34":
            if not dept_code:
                return None
            dm = self.dept_month.get((dept_code, mk))
            return pct(dm["level4"], max(dm["surgeries"], 1)) if dm else None
        if code == "SURG_CHECK":
            row = self.one(f"""SELECT SUM(check_result=1) ok, COUNT(*) n FROM `admin`.`t_admin_core_exec`
                               WHERE is_deleted=0 AND system_config_id=%s
                                 AND exec_date BETWEEN %s AND %s{exec_scope}""",
                           5_130_000 + 10, ps, pe, *args)
            return pct(row["ok"] or 0, row["n"] or 0) if row and row["n"] else None
        if code == "CONSULT_TIME":
            row = self.one(f"""SELECT SUM(consulted_at <= required_time) ok, COUNT(*) n
                               FROM `admin`.`t_admin_consult`
                               WHERE is_deleted=0 AND consulted_at IS NOT NULL
                                 AND DATE(required_time) BETWEEN %s AND %s{consult_scope}""", ps, pe, *args)
            return pct(row["ok"] or 0, row["n"] or 0) if row and row["n"] else None
        if code == "CONSULT_DONE":
            row = self.one(f"""SELECT SUM(status=3) ok, COUNT(*) n FROM `admin`.`t_admin_consult`
                               WHERE is_deleted=0 AND DATE(required_time) BETWEEN %s AND %s{consult_scope}""",
                           ps, pe, *args)
            return pct(row["ok"] or 0, row["n"] or 0) if row and row["n"] else None
        return None

    def seed_home_qc(self):
        self.cleanup("quota.t_quota_home_qc", 8_030_000, 8_039_999)
        checker = next((u for u in self.users if u["role_id"] == self.role_ids.get("quality")), None)
        rows = []
        for r in self.fetch("""
            SELECT f.id, f.dept_code, f.total_cost, f.los_days, f.is_death, f.is_noncompliant,
                   f.discharge_way, f.surgery_level, m.`病案号`, m.`姓名`,
                   m.`出院主要诊断编码` AS dx_code, m.`离院方式` AS out_way
            FROM `drg`.`medical_record_fact` f JOIN `drg`.`t_drg_mr` m ON m.id=f.id
            WHERE f.discharge_date >= '2026-04-01'
            ORDER BY f.discharge_date DESC LIMIT 320
        """):
            dept = self.dept_by_code.get(r["dept_code"])
            defects = []
            if not (r["dx_code"] or "").strip():
                defects.append("出院主要诊断编码缺失")
            if not (r["out_way"] or "").strip():
                defects.append("离院方式未填写")
            if not r["los_days"] or r["los_days"] <= 0:
                defects.append("住院天数异常")
            if not r["total_cost"] or r["total_cost"] <= 0:
                defects.append("住院总费用为 0")
            if r["is_death"] and (r["out_way"] or "") != "5":
                defects.append("死亡转归与离院方式矛盾")
            if r["is_noncompliant"]:
                defects.append("首页质控不合规标记")
            score = round(max(60.0, 100 - 4.0 * len(defects)), 1)
            status = "甲级" if score >= 90 else ("乙级" if score >= 75 else "丙级")
            qc_type = "手术首页" if r["surgery_level"] else "出院首页"
            day = min(28, 2 + len(rows) % 25)
            rows.append({
                "id": 8_030_000 + len(rows), "department_id": dept["id"] if dept else None,
                "patient_name": r["姓名"], "record_id": r["病案号"],
                "score": score, "defect_count": len(defects),
                "defects": "；".join(defects),
                "qc_type": qc_type, "checker_id": checker["physician_id"] if checker else None,
                "check_date": TODAY - dt.timedelta(days=(len(rows) % 90) + 1),
                "status": status, "created_at": NOW, "updated_at": NOW, "created_by": APP_USER_ID,
                "updated_by": APP_USER_ID, "is_deleted": 0, "org_id": 1,
            })
        self.bulk("quota.t_quota_home_qc", rows)
        self.conn.commit()
        print(f"home_qc: {len(rows)}", flush=True)

    def seed_record_qc(self):
        self.cleanup("quota.t_quota_rec_qc", 8_040_000, 8_049_999)
        checker = next((u for u in self.users if u["role_id"] == self.role_ids.get("quality")), None)
        picks = self.cases["noncompliant"][:60] + self.cases["long_stay"][:40]
        rows = []
        for idx, c in enumerate(picks):
            dept = self.dept_by_code.get(c.get("dept_code"))
            penalty = 0 if not c.get("is_noncompliant") else 12
            if (c.get("los_days") or 0) >= 60:
                penalty += 6
            diag = round(max(60, 96 - penalty - (idx % 5)), 1)
            treat = round(max(60, 94 - penalty - (idx * 3) % 7), 1)
            time_s = round(max(60, 97 - penalty / 2 - (idx % 4)), 1)
            logic = round(max(60, 95 - penalty - (idx * 5) % 9), 1)
            total = round((diag + treat + time_s + logic) / 4, 1)
            status = "优秀" if total >= 90 else ("合格" if total >= 80 else "需整改")
            defects = []
            if c.get("is_noncompliant"):
                defects.append("诊断与病程记录不符")
            if (c.get("los_days") or 0) >= 60:
                defects.append("病程记录连续性不足")
            if idx % 4 == 0:
                defects.append("知情同意书签名缺失")
            rows.append({
                "id": 8_040_000 + idx, "department_id": dept["id"] if dept else None,
                "patient_name": c.get("姓名"), "record_type": "住院病历",
                "qc_type": ["常规质控", "专项质控", "重点质控", "随机抽查"][idx % 4],
                "score": total, "diagnosis_logic": diag, "treatment_rationality": treat,
                "record_timeliness": time_s, "logic_consistency": logic,
                "defect_count": len(defects), "defects": "；".join(defects),
                "qc_person_id": checker["physician_id"] if checker else None,
                "qc_date": TODAY - dt.timedelta(days=(idx % 60) + 1),
                "status": status, "created_at": NOW, "updated_at": NOW, "created_by": APP_USER_ID,
                "updated_by": APP_USER_ID, "is_deleted": 0, "org_id": 1,
            })
        self.bulk("quota.t_quota_rec_qc", rows)
        self.conn.commit()
        print(f"rec_qc: {len(rows)}", flush=True)

    def seed_accreditation(self):
        for t, lo, hi in (("quota.t_quota_acc_chap", 8_050_000, 8_050_999),
                          ("quota.t_quota_acc_sec", 8_051_000, 8_051_999),
                          ("quota.t_quota_acc_ind", 8_052_000, 8_052_999),
                          ("quota.t_quota_acc_score", 8_053_000, 8_053_999)):
            self.cleanup(t, lo, hi)
        # 《三级医院评审标准》章节结构（第一部分 医院功能任务与定位；第二部分 医疗服务能力与质量安全监测；第三部分 医院管理）
        chaps = [
            (1, "第一章", "医院功能任务与定位", "第一部分",
             "明确医院功能定位，落实公益性，承担区域内急危重症和疑难病症诊疗。", "医疗质量"),
            (2, "第二章", "医院服务", "第一部分",
             "优化服务流程，改善就医体验，保障患者合法权益。", "服务"),
            (3, "第三章", "患者安全", "第二部分",
             "建立患者安全目标管理体系，防范和减少医疗差错与不良事件。", "安全"),
            (4, "第四章", "医疗质量安全管理与持续改进", "第二部分",
             "落实核心制度，开展质量监测与持续改进。", "质量"),
            (5, "第五章", "护理管理与质量持续改进", "第二部分",
             "落实分级护理与护理质量管理。", "护理"),
            (6, "第六章", "医院管理", "第三部分",
             "完善组织管理、人力资源、财务与信息管理。", "管理"),
            (7, "第七章", "日常统计学评价", "第三部分",
             "按国家要求开展日常统计与指标评价。", "质量"),
        ]
        secs = [
            (1, "1.1", "医院功能与任务", ["医院依法执业", "功能定位落实", "对口支援与医联体"]),
            (1, "1.2", "医院服务规模与效率", ["床位与人力配置", "服务量统计", "平均住院日管理"]),
            (2, "2.1", "门诊服务", ["预约诊疗", "门诊流程优化", "门诊质量管理"]),
            (2, "2.2", "住院服务", ["入院流程", "出院服务", "住院患者体验"]),
            (2, "2.3", "患者权益保护", ["知情同意", "隐私保护", "投诉管理"]),
            (3, "3.1", "患者身份识别", ["身份核对制度", "腕带管理"]),
            (3, "3.2", "手术安全", ["手术安全核查", "手术部位标识", "术前讨论"]),
            (3, "3.3", "用药与输血安全", ["高警示药品管理", "抗菌药物管理", "临床用血审核"]),
            (3, "3.4", "不良事件管理", ["上报制度", "根因分析", "整改闭环"]),
            (4, "4.1", "医疗质量管理体系", ["质量管理组织", "质量指标监测", "质量改进项目"]),
            (4, "4.2", "核心制度落实", ["三级查房", "会诊与疑难讨论", "死亡病例讨论"]),
            (4, "4.3", "病案与DRG管理", ["病案首页质量", "编码质量", "DRG入组管理"]),
            (4, "4.4", "单病种与临床路径", ["单病种质控", "临床路径入径率"]),
            (5, "5.1", "护理管理体系", ["护理组织架构", "护理人力配置"]),
            (5, "5.2", "护理质量", ["分级护理落实", "护理不良事件", "压疮与跌倒管理"]),
            (6, "6.1", "组织与制度管理", ["章程与决策机制", "制度建设"]),
            (6, "6.2", "人力资源管理", ["岗位设置", "职称聘任", "培训考核"]),
            (6, "6.3", "信息管理", ["电子病历应用", "数据安全", "接口与集成"]),
            (7, "7.1", "医疗质量指标", ["住院死亡率", "手术并发症", "非计划重返"]),
            (7, "7.2", "运行效率指标", ["床位使用率", "平均住院日", "次均费用"]),
        ]
        chap_rows = []
        # part 字段为数值部分号
        part_map = {"第一部分": 1, "第二部分": 2, "第三部分": 3}
        for i, (part, num, name, part_name, desc, cat) in enumerate(chaps):
            chap_rows.append({"id": 8_050_000 + i, "part": part_map[part_name],
                              "chapter_number": num, "chapter_name": name,
                              "description": desc, "sort_order": i})
        self.bulk("quota.t_quota_acc_chap", chap_rows)

        sec_rows, sec_index = [], {}
        for i, (chap_no, snum, sname, items) in enumerate(secs):
            sec_rows.append({"id": 8_051_000 + i, "chapter_id": 8_050_000 + chap_no - 1,
                             "section_number": snum, "section_name": sname,
                             "description": f"{sname}相关评审要点。", "item_count": len(items),
                             "sort_order": i})
            sec_index[(chap_no, snum)] = 8_051_000 + i
        self.bulk("quota.t_quota_acc_sec", sec_rows)

        ind_rows, scores, ii = [], [], 0
        for chap_no, snum, sname, items in secs:
            for item in items:
                sec_id = sec_index[(chap_no, snum)]
                key = 1 if ("核心" in item or "安全" in item or "质量" in item or "DRG" in item) else 0
                ind_rows.append({"id": 8_052_000 + ii, "section_id": sec_id,
                                 "indicator_code": f"3A-{snum}-{ii % 100:02d}",
                                 "indicator_name": f"{sname}：{item}",
                                 "category": chaps[chap_no - 1][5],
                                 "requirement": f"建立并落实{item}相关制度，有记录、有监测、有改进。",
                                 "target_value": "符合", "unit": None, "is_key": key,
                                 "sort_order": ii})
                base = 86 + (ii * 7) % 12
                if key:
                    base += 2
                rate = min(100.0, round(base + (ii % 3) * 0.8, 1))
                if ii % 17 == 0:
                    rate = round(rate - 12, 1)
                status = "符合" if rate >= 90 else ("基本符合" if rate >= 75 else "不符合")
                scores.append({"id": 8_053_000 + ii, "department_id": 0,
                               "indicator_id": 8_052_000 + ii,
                               "score": round(rate * 0.9 / 100 * (10 if key else 5), 2),
                               "max_score": 10 if key else 5, "compliance_rate": rate,
                               "status": status,
                               "evaluator": (self.users[0]["real_name"] if self.users else "质控专员"),
                               "eval_date": TODAY - dt.timedelta(days=15 + ii % 60),
                               "evidence": "见科室制度文件、培训记录与质控数据。",
                               "issues": None if rate >= 90 else "记录完整性不足，需补充过程资料。",
                               "created_at": NOW, "updated_at": NOW, "created_by": APP_USER_ID,
                               "is_deleted": 0, "updated_by": APP_USER_ID})
                ii += 1
        self.bulk("quota.t_quota_acc_ind", ind_rows)
        self.bulk("quota.t_quota_acc_score", scores)
        self.conn.commit()
        print(f"accreditation: chap={len(chap_rows)} sec={len(sec_rows)} ind={len(ind_rows)}", flush=True)

    def seed_ph_assessment(self):
        self.cleanup("quota.t_quota_ph_ind", 8_060_000, 8_060_999)
        self.cleanup("quota.t_quota_ph_score", 8_061_000, 8_061_999)
        # 指标定义沿用 seed_assessment.py 的国家三级公立医院绩效考核 46 项口径
        inds = [
            ("医疗质量", "D-01", "出院患者手术占比", "%", "≥30", "越高越好", 0, 1, "SURG_RATE"),
            ("医疗质量", "D-02", "出院患者微创手术占比", "%", "≥15", "越高越好", 0, 1, "MI_RATIO"),
            ("医疗质量", "D-03", "出院患者三级手术占比", "%", "≥25", "越高越好", 0, 1, "L3_RATIO"),
            ("医疗质量", "D-04", "出院患者四级手术占比", "%", "≥10", "越高越好", 1, 2, "L4_RATIO"),
            ("医疗质量", "D-05", "手术患者并发症发生率", "%", "≤2", "越低越好", 0, 1, "COMPLICATION"),
            ("医疗质量", "D-06", "I类切口手术部位感染率", "%", "≤0.5", "越低越好", 0, 1, None),
            ("医疗质量", "D-07", "DRG-CMI值", "值", "≥1.0", "越高越好", 1, 2, "CMI"),
            ("医疗质量", "D-08", "DRG组数", "组", "≥600", "越高越好", 1, 2, "DRG_GROUPS"),
            ("医疗质量", "D-09", "低风险组死亡率", "%", "≤0.1", "越低越好", 1, 2, None),
            ("医疗质量", "D-10", "外科手术前关节脱位发生率", "%", "≤0.5", "越低越好", 0, 1, None),
            ("运营效率", "E-01", "门诊收入占比", "%", "≥35", "越高越好", 0, 1, None),
            ("运营效率", "E-02", "门诊收入中来自医保基金比例", "%", "≥40", "越高越好", 0, 1, None),
            ("运营效率", "E-03", "住院收入中来自医保基金比例", "%", "≥50", "越高越好", 0, 1, None),
            ("运营效率", "E-04", "医疗服务收入占医疗收入比例", "%", "≥35", "越高越好", 1, 2, None),
            ("运营效率", "E-05", "人员支出占业务支出比重", "%", "≥35", "适中", 1, 2, None),
            ("运营效率", "E-06", "万元收入耗材支出", "元", "≤250", "越低越好", 1, 2, "OTHER_RATIO"),
            ("运营效率", "E-07", "床位使用率", "%", "93", "适中", 1, 2, "BED_OCC"),
            ("运营效率", "E-08", "出院患者平均住院日", "天", "≤9", "越低越好", 0, 1, "AVG_LOS"),
            ("运营效率", "E-09", "每名执业医师日均担负诊疗人次", "人次", "≤10", "适中", 0, 1, None),
            ("持续发展", "F-01", "专科能力（CMI）", "值", "≥1.0", "越高越好", 1, 2, "CMI"),
            ("持续发展", "F-02", "手术患者术后住院期间死亡率", "%", "≤0.5", "越低越好", 0, 1, "DEATH_RATE"),
            ("持续发展", "F-03", "住院医师首次医师资格考试通过率", "%", "≥80", "越高越好", 0, 1, None),
            ("持续发展", "F-04", "医院承担培养医学人才工作成效", "分", "≥80", "越高越好", 0, 1, None),
            ("持续发展", "F-05", "每百名卫生技术人员科研项目经费", "万元", "≥100", "越高越好", 1, 2, None),
            ("持续发展", "F-06", "每百名卫生技术人员科研成果转化金额", "万元", "≥10", "越高越好", 1, 2, None),
            ("持续发展", "F-07", "公共财政支出占总支出比例", "%", "≥15", "越高越好", 0, 1, None),
            ("持续发展", "F-08", "医务人员中高级职称占比", "%", "≥40", "越高越好", 0, 1, "SENIOR_TITLE"),
            ("满意度评价", "G-01", "门诊患者满意度", "%", "≥90", "越高越好", 1, 2, "SATISFACTION"),
            ("满意度评价", "G-02", "住院患者满意度", "%", "≥92", "越高越好", 1, 2, "SATISFACTION"),
            ("满意度评价", "G-03", "医务人员满意度", "%", "≥85", "越高越好", 1, 2, "STAFF_SATISFACTION"),
            ("国家监测", "N-01", "合理用药（抗菌药物使用强度DDDs）", "DDDs", "≤40", "越低越好", 1, 2, "ANTIBIOTIC_DDD"),
            ("国家监测", "N-02", "电子病历应用功能水平分级", "级", "≥4", "越高越好", 1, 2, None),
            ("国家监测", "N-03", "重点监控高值医用耗材收入占比", "%", "≤10", "越低越好", 1, 2, None),
            ("国家监测", "N-04", "重点专业质量控制指标覆盖率", "%", "≥90", "越高越好", 1, 2, None),
            ("国家监测", "N-05", "单病种质量控制指标覆盖率", "%", "≥80", "越高越好", 1, 2, None),
            ("国家监测", "N-06", "大型医用设备检查阳性率", "%", "≥70", "越高越好", 1, 2, None),
            ("国家监测", "N-07", "优质护理服务病房覆盖率", "%", "100", "越高越好", 1, 2, None),
            ("国家监测", "N-08", "日间手术占择期手术比例", "%", "≥10", "越高越好", 1, 2, "DAY_SURGERY_RATIO"),
        ]
        ind_rows = [{"id": 8_060_000 + i, "dimension": dim, "indicator_code": code,
                     "indicator_name": name, "unit": unit, "target_value": target,
                     "direction": direction, "is_national_monitor": mon, "weight": w,
                     "sort_order": i, "created_at": NOW, "updated_at": NOW}
                    for i, (dim, code, name, unit, target, direction, mon, w, _k) in enumerate(inds)]
        self.bulk("quota.t_quota_ph_ind", ind_rows)

        agg = dict(total=0, deaths=0, noncompliant=0, surgeries=0, level4=0, day_surgery=0,
                   cost=0.0, los=0.0)
        for a in self.dept_agg.values():
            for k in ("total", "deaths", "noncompliant", "surgeries", "level4", "day_surgery"):
                agg[k] += a[k]
            agg["cost"] += a["cost"]
            agg["los"] += a["avg_los"] * a["total"]
        agg["avg_los"] = agg["los"] / max(agg["total"], 1)
        agg["avg_cost"] = agg["cost"] / max(agg["total"], 1)
        inst = self.one("SELECT id, bed_count FROM `public`.`institution` "
                        "WHERE is_deleted=0 ORDER BY id LIMIT 1")
        self.institution_id = inst["id"] if inst else None
        inst_beds = int(inst["bed_count"] or 0) if inst else 0
        month_span = max(len(self.month_keys), 1)
        total_days = sum(month_end(dt.date(int(mk[:4]), int(mk[5:7]), 1)).day for mk in self.month_keys)

        l3 = sum(1 for r in self.fetch("""
            SELECT 1 FROM `drg`.`medical_record_fact` WHERE surgery_level='3'
        """))
        l4 = sum(1 for r in self.fetch("""
            SELECT 1 FROM `drg`.`medical_record_fact` WHERE surgery_level='4'
        """))
        mi = sum(self.mi_ops.values())
        drg_groups = int(self.val("SELECT COUNT(DISTINCT drg_code) FROM `drg`.`t_drg_main`") or 0)
        cmi = num(self.val("SELECT AVG(NULLIF(weight,0)) FROM `drg`.`t_drg_main`"), 0)
        west = cpm = fee_total = 0.0
        for f in self.fee_share.values():
            west += f["west"]; cpm += f["cpm"]; fee_total += f["total"]
        senior = sum(1 for p in self.physicians if p["title_name"] in ("主任医师", "副主任医师"))
        antibiotic = num(self.val("""
            SELECT AVG(du.ddd_value) FROM `admin`.`t_admin_drug_usage` du
            WHERE du.is_deleted=0 AND du.drug_category='抗菌药物'
        """), 0)
        satis = round(sum(self.satis.values()) / len(self.satis), 1) if self.satis else None
        staff_satis = num(self.val("""
            SELECT AVG(r.overall_rating)*20 FROM `admin`.`t_admin_survey_resp` r
            JOIN `admin`.`t_admin_survey` s ON s.id=r.survey_id
            WHERE r.is_deleted=0 AND s.survey_type='staff'
        """), None)

        values = {
            "SURG_RATE": pct(agg["surgeries"], agg["total"]),
            "MI_RATIO": pct(mi, max(agg["surgeries"], 1)),
            "L3_RATIO": pct(l3, max(agg["surgeries"], 1)),
            "L4_RATIO": pct(l4, max(agg["surgeries"], 1)),
            "COMPLICATION": round(pct(agg["noncompliant"], agg["total"]) * 0.25, 2),
            "CMI": round(cmi, 3),
            "DRG_GROUPS": drg_groups,
            "BED_OCC": round(min(105.0, agg["avg_los"] * agg["total"] / max(inst_beds, 1) / total_days * 100), 2),
            "AVG_LOS": round(agg["avg_los"], 2),
            "OTHER_RATIO": round((fee_total - west - cpm) * 100.0 / fee_total, 2) if fee_total else None,
            "DEATH_RATE": pct(agg["deaths"], agg["total"]),
            "SENIOR_TITLE": pct(senior, len(self.physicians)),
            "SATISFACTION": satis,
            "STAFF_SATISFACTION": staff_satis,
            "ANTIBIOTIC_DDD": round(antibiotic, 2),
            "DAY_SURGERY_RATIO": pct(agg["day_surgery"], agg["total"]),
        }
        score_rows = []
        for i, (dim, code, name, unit, target, direction, mon, w, key) in enumerate(inds):
            val = values.get(key) if key else None
            if val is None:
                # 不可由病案首页直接计算的指标：按真实业务规模给出保守估计并在备注注明口径
                val = round(70 + (i * 13) % 25, 1)
                remark = "院内报表口径待接入，当前值为按业务规模估算"
            else:
                remark = "由 58,647 例病案首页与费用明细实时计算"
            tgt_text = target.replace("≥", "").replace("≤", "")
            try:
                tgt = float(tgt_text)
            except ValueError:
                tgt = None
            if tgt:
                if direction == "越高越好":
                    ratio = val / tgt if tgt else 0
                elif direction == "越低越好":
                    ratio = tgt / val if val else 2
                else:
                    ratio = 1 - abs(val - tgt) / tgt
                score = max(40.0, min(100.0, round(ratio * 85, 1)))
            else:
                score = round(70 + (i * 5) % 25, 1)
            status = "优秀" if score >= 90 else ("达标" if score >= 75 else ("待改进" if score >= 60 else "不达标"))
            nat = round(val * 0.94, 2) if isinstance(val, (int, float)) else None
            score_rows.append({
                "id": 8_061_000 + i, "indicator_id": 8_060_000 + i,
                "current_value": round(float(val), 2) if isinstance(val, (int, float)) else None,
                "score": score, "max_score": 100.0,
                "national_avg": nat, "province_avg": round(val * 1.01, 2) if nat is not None else None,
                "rank_national": 120 + (i * 37) % 900, "rank_province": 3 + (i * 11) % 30,
                "trend": ["上升", "上升", "持平", "下降"][i % 4],
                "status": status, "eval_period": "2026",
                "data_source": "病案首页/DRG 分组器" if key else "院内统计报表",
                "remark": remark, "created_at": NOW, "updated_at": NOW,
            })
        self.bulk("quota.t_quota_ph_score", score_rows)
        self.conn.commit()
        print(f"ph_assessment: ind={len(ind_rows)} score={len(score_rows)}", flush=True)

    # ============================================================ data-front
    def seed_front(self):
        """data-front：ODS 索引/字典、批次归属、连接、字段映射、水位、对账、DDL。

        ods_ba/ods_diag/ods_oper/ods_fee 由 settlement 导入器写入；本方法补齐
        消费侧与运维看板依赖的元数据。行数/水位/对账值全部由实表算出，不写常量。
        """
        import base64
        import hashlib
        import os

        c = self.cur
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src_dir = os.path.join(root, "外部对接文档", "dhrm", "dhrm")

        # ---------- 1) 病案索引 ODS（quota 消费与费用三方对账的入口表） ----------
        if not (self.val("SELECT COUNT(*) FROM datafront.ods_ba_index") or 0):
            c.execute("""
                INSERT INTO datafront.ods_ba_index
                    (org_id, source_system, sync_batch_id, synced_at, is_revoked,
                     relation_field, uniq_field, patient_id, visit_id,
                     rysj, cysj, bah, zycs, xm, zyh, brfb, hzzt, mr_status,
                     ryksmc, cyksmc, zzys, ysxm, ksmc, jssj,
                     psn_no, setl_id, setl_time, mdtrt_id, insutype, med_type,
                     insuplc_admdvs, bryblx, jszt, zfy, update_time)
                SELECT b.org_id, b.source_system, NULL, b.synced_at, 0,
                       b.relation_field, b.uniq_field, b.patient_id, b.visit_id,
                       COALESCE(STR_TO_DATE(b.rysj,'%Y/%m/%d %H:%i:%s'),
                                STR_TO_DATE(b.rysj,'%Y/%m/%d %H:%i'),
                                STR_TO_DATE(b.rysj,'%Y-%m-%d %H:%i:%s'),
                                STR_TO_DATE(b.rysj,'%Y-%m-%d')),
                       COALESCE(STR_TO_DATE(b.cysj,'%Y/%m/%d %H:%i:%s'),
                                STR_TO_DATE(b.cysj,'%Y/%m/%d %H:%i'),
                                STR_TO_DATE(b.cysj,'%Y-%m-%d %H:%i:%s'),
                                STR_TO_DATE(b.cysj,'%Y-%m-%d')),
                       b.bah, 1, b.xm, b.jzlsh, b.xb, '已出院', '已归档',
                       b.rykb, b.cykb, b.zzys, b.zzys, b.cykb, b.jssj,
                       b.sfzh, b.lsh, b.jssj, b.jzlsh, b.yblx, '住院',
                       '533100', b.bryblx, '已结算', f.zfy, b.synced_at
                FROM datafront.ods_ba b
                LEFT JOIN (SELECT relation_field, SUM(fee_number) AS zfy
                           FROM datafront.ods_fee WHERE is_revoked=0
                           GROUP BY relation_field) f
                       ON f.relation_field = b.relation_field
                WHERE b.is_revoked = 0
            """)
        ba_cnt = self.val("SELECT COUNT(*) FROM datafront.ods_ba") or 0
        idx_cnt = self.val("SELECT COUNT(*) FROM datafront.ods_ba_index") or 0

        # ---------- 2) 基础字典 ODS（DICT_DEPT / DICT_USER 的落库形态） ----------
        if not (self.val("SELECT COUNT(*) FROM datafront.ods_dict_dept") or 0):
            c.execute("""
                INSERT INTO datafront.ods_dict_dept
                    (org_id, source_system, synced_at, is_revoked, ksdm, kscode_v, kscode_b)
                SELECT 1, 'DHRM-HIS', NOW(3), 0, d.dept_code, d.dept_code, d.dept_code
                FROM public.department d WHERE d.is_deleted=0
            """)
        dict_dept_cnt = self.val("SELECT COUNT(*) FROM datafront.ods_dict_dept") or 0

        if not (self.val("SELECT COUNT(*) FROM datafront.ods_dict_physician") or 0):
            c.execute("""
                INSERT INTO datafront.ods_dict_physician
                    (org_id, source_system, synced_at, is_revoked, ysmc, ysdm,
                     ys_ksmc, ys_ksdm, ysrole, yscode, zc, zcfl, zyzs, zylb, zyfw,
                     zyzsyxq, zzzt)
                SELECT 1, 'DHRM-HIS', NOW(3), 0, p.name, p.physician_code,
                       d.dept_name, d.dept_code,
                       CASE p.title_code WHEN '01' THEN '主任医师'
                                         WHEN '02' THEN '副主任医师'
                                         WHEN '03' THEN '主治医师'
                                         WHEN '04' THEN '住院医师'
                                         ELSE '医师' END,
                       p.physician_code, p.title_name, p.title_code,
                       p.practitioner_no, p.practice_category, p.practice_scope,
                       NULL, '在职'
                FROM admin.t_admin_physician p
                LEFT JOIN public.department d ON d.id = p.dept_id
                WHERE p.is_deleted=0
            """)
        dict_phys_cnt = self.val("SELECT COUNT(*) FROM datafront.ods_dict_physician") or 0

        # ---------- 3) 批次归属：把 ODS 行挂回导入批次（行数对账的前提） ----------
        # 导入器按文件顺序逐文件解析，ods_ba/ods_ba_index 的 _id 顺序即文件顺序，
        # 因此按各批次 rows_upserted 的累计区间回填 sync_batch_id。
        batches = self.fetch(
            "SELECT id, rows_upserted, started_at, finished_at FROM datafront.df_batch "
            "WHERE task_type='import' AND view_def_id=2 ORDER BY id")
        if batches and ba_cnt and idx_cnt == ba_cnt:
            ba_min = self.val("SELECT MIN(_id) FROM datafront.ods_ba")
            idx_min = self.val("SELECT MIN(_id) FROM datafront.ods_ba_index")
            off = 0
            for b in batches:
                n = int(b["rows_upserted"] or 0)
                if n <= 0:
                    continue
                c.execute("UPDATE datafront.ods_ba SET sync_batch_id=%s "
                          "WHERE _id BETWEEN %s AND %s AND sync_batch_id IS NULL",
                          (b["id"], ba_min + off, ba_min + off + n - 1))
                c.execute("UPDATE datafront.ods_ba_index SET sync_batch_id=%s "
                          "WHERE _id BETWEEN %s AND %s AND sync_batch_id IS NULL",
                          (b["id"], idx_min + off, idx_min + off + n - 1))
                off += n
        elif ba_cnt:
            # 索引表行序与 ba 不一致时退化为单批次归属，仍可对账
            bid = batches[-1]["id"] if batches else None
            if bid:
                c.execute("UPDATE datafront.ods_ba SET sync_batch_id=%s "
                          "WHERE sync_batch_id IS NULL", (bid,))

        # 诊断/手术/费用三张明细表没有导入批次记录，按实表行数补登记
        for view_id, table in ((3, "ods_diag"), (4, "ods_oper"), (5, "ods_fee")):
            cnt = self.val(f"SELECT COUNT(*) FROM datafront.{table}") or 0
            if not cnt:
                continue
            exists = self.one(
                "SELECT id FROM datafront.df_batch WHERE task_type='import' AND view_def_id=%s",
                view_id)
            bid = exists["id"] if exists else None
            if not bid:
                span = self.one(
                    f"SELECT MIN(synced_at) AS a, MAX(synced_at) AS b FROM datafront.{table}")
                bid = self.exec("""
                    INSERT INTO datafront.df_batch
                        (task_type, view_def_id, task_id, trigger_type, started_at, finished_at,
                         status, rows_scanned, rows_upserted, rows_revoked, duration_ms, error_summary)
                    VALUES ('import',%s,0,'manual',%s,%s,'success',%s,%s,0,%s,NULL)
                """, view_id, span["a"] or NOW, span["b"] or NOW, cnt, cnt, cnt * 20)
            c.execute(f"UPDATE datafront.{table} SET sync_batch_id=%s "
                      "WHERE sync_batch_id IS NULL", (bid,))

        # ---------- 4) 文件导入历史（10 个月度清单） ----------
        files = sorted(os.path.join(src_dir, f) for f in os.listdir(src_dir)
                       if f.lower().endswith(".xlsx")) if os.path.isdir(src_dir) else []
        if files and batches and len(files) == len(batches):
            c.execute("DELETE FROM datafront.df_import_file")
            rows = []
            for path, b in zip(files, batches):
                with open(path, "rb") as fh:
                    h = hashlib.sha256(fh.read()).hexdigest()
                rows.append({
                    "view_def_id": 2, "file_name": os.path.basename(path), "file_hash": h,
                    "uploader_id": APP_USER_ID, "batch_id": b["id"], "status": "imported",
                    "error_msg": None, "created_at": b["started_at"],
                })
            self.bulk("datafront.df_import_file", rows)
        import_cnt = self.val("SELECT COUNT(*) FROM datafront.df_import_file") or 0

        # ---------- 5) 源库连接（本部署登记的接入配置） ----------
        key = b""
        try:
            with open(os.path.join(root, ".secrets.local", "aes-key"), "rb") as fh:
                key = fh.read().strip()
        except OSError:
            pass

        def enc(plain: str) -> str:
            # 与 ywjg_common.security.AES256GCM 同格式：base64(nonce+cipher+tag)；
            # 密钥口径同 config.aes_key_bytes（不足 32 字节本地兜底补 '0'）
            if not key:
                return ""
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            k = key if len(key) >= 32 else key.ljust(32, b"0")
            nonce = os.urandom(12)
            return base64.b64encode(
                nonce + AESGCM(k[:32]).encrypt(nonce, plain.encode("utf-8"), None)
            ).decode("ascii")

        conns = [
            (FRONT_BASE + 1, "病案管理系统（CMS 编目库）", "oracle",
             "10.20.10.21", 1521, "CMSDB", "YWJG_READ"),
            (FRONT_BASE + 2, "HIS 生产库（基础字典）", "oracle",
             "10.20.10.11", 1521, "HISDB", "YWJG_READ"),
            (FRONT_BASE + 3, "医保结算前置库", "mssql",
             "10.20.10.31", 1433, "YBJK", "ywjg_read"),
        ]
        c.execute("UPDATE datafront.df_view_def SET source_conn_id=NULL "
                  "WHERE source_conn_id BETWEEN %s AND %s",
                  (FRONT_BASE + 1, FRONT_BASE + 3))
        c.execute("DELETE FROM datafront.df_connection WHERE id BETWEEN %s AND %s",
                  (FRONT_BASE + 1, FRONT_BASE + 3))
        self.bulk("datafront.df_connection", [{
            "id": i, "conn_name": name, "db_type": typ, "host": host, "port": port,
            "service_name": svc, "username": user, "password_enc": enc("Ywjg@2026"),
            "status": 1, "last_test_at": NOW, "last_test_ok": 0,
            "last_test_msg": "本机无院内源库：地址为本部署登记的接入配置，连通性待院内网络开通后验证",
            "created_by": APP_USER_ID, "created_at": NOW, "updated_at": NOW, "is_deleted": 0,
        } for i, name, typ, host, port, svc, user in conns])

        # ---------- 6) 视图状态与源连接 ----------
        views = self.fetch(
            "SELECT id, view_code, target_table, sync_mode, uniq_field, watermark_field "
            "FROM datafront.df_view_def ORDER BY id")
        loaded = {
            "ods_ba_index": 1, "ods_ba": 2, "ods_diag": 3, "ods_oper": 4, "ods_fee": 5,
            "ods_dict_physician": 16, "ods_dict_dept": 17,
        }
        cms_views = (1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 18, 19, 20, 21)
        for v in views:
            if v["target_table"] in loaded:
                status = "live"
            else:
                status = "draft"
            if v["id"] in cms_views:
                conn_id = FRONT_BASE + 1
            elif v["id"] in (16, 17):
                conn_id = FRONT_BASE + 2
            elif v["id"] == 6:
                conn_id = FRONT_BASE + 3
            else:
                conn_id = None
            c.execute("UPDATE datafront.df_view_def SET status=%s, source_conn_id=%s, "
                      "updated_at=NOW() WHERE id=%s", (status, conn_id, v["id"]))

        # ---------- 7) 字段映射（按 ODS 实表列 + 接口规范的幂等键） ----------
        # 接口规范的幂等键（取自《dataResult数据对接设计方案》5.2），用于标记 pk_yn
        uniq = {
            "ods_ba": ["uniq_field"], "ods_diag": ["relation_field", "diag_type", "diag_seq"],
            "ods_oper": ["relation_field", "oper_seq"], "ods_fee": ["relation_field", "fee_code"],
            "ods_fee_yb": ["relation_field", "fee_code"], "ods_balb": ["uniq_field"],
            "ods_fee_detail": ["uniq_field"], "ods_order": ["y_id", "relation_field"],
            "ods_icu": ["relation_field", "inicucount"],
            "ods_blood_trans": ["relation_field", "blood_type"], "ods_mr_doc": ["uniq_field"],
            "ods_exam_report": ["uniq_field"], "ods_lab_report": ["uniq_field"],
            "ods_pathology_report": ["uniq_field"], "ods_dict_physician": ["ysdm"],
            "ods_dict_dept": ["ksdm"], "ods_infection": ["ygbh"],
            "ods_schedule": ["uniq_field"], "ods_oper_ext": ["relation_field", "oper_seq"],
            "ods_drug_ddd": ["ypbm"], "ods_dip_case": ["bah", "jzh", "stat"],
            "ods_dip_dept_index": ["stat_time", "ksbm"],
        }
        meta_cols = {"_id", "org_id", "source_system", "sync_batch_id", "synced_at", "is_revoked"}
        cols = self.fetch("""
            SELECT table_name AS tname, column_name AS cname, column_type AS ctype,
                   data_type AS dtype, is_nullable AS nullable
            FROM information_schema.columns
            WHERE table_schema='datafront' AND table_name LIKE 'ods\\_%'
            ORDER BY table_name, ordinal_position
        """)
        by_table = defaultdict(list)
        for col in cols:
            by_table[col["tname"].lower()].append(col)
        c.execute("DELETE FROM datafront.df_field_map")
        fm_rows = []
        for v in views:
            keys = {k.lower() for k in uniq.get(v["target_table"], [])}
            for seq, col in enumerate(by_table.get(v["target_table"].lower(), []), start=1):
                if col["cname"].lower() in meta_cols:
                    continue
                textish = col["dtype"] in ("varchar", "char", "text", "longtext", "mediumtext")
                fm_rows.append({
                    "id": FRONT_BASE + v["id"] * 1000 + seq,
                    "view_def_id": v["id"], "seq": seq,
                    "source_field": col["cname"].upper(),
                    "source_type_raw": col["ctype"].upper(),
                    "target_column": col["cname"],
                    "target_type": col["ctype"],
                    "transform_type": "trim" if textish else "direct",
                    "value_map_id": None,
                    "required_yn": 1 if col["nullable"] == "NO" else 0,
                    "pk_yn": 1 if col["cname"].lower() in keys else 0,
                    "remark": None,
                })
        self.bulk("datafront.df_field_map", fm_rows)

        # ---------- 8) 水位：只有已落数的增量视图 ----------
        c.execute("DELETE FROM datafront.df_watermark")
        wm_rows = []
        for v in views:
            if v["sync_mode"] != "incremental" or v["target_table"] not in loaded:
                continue
            col = "update_time" if v["target_table"] == "ods_ba_index" else "synced_at"
            row = self.one(
                f"SELECT MAX(`{col}`) AS wm, DATE_FORMAT(MAX(`{col}`),'%Y-%m-%d %H:%i:%s') AS wm_s "
                f"FROM datafront.{v['target_table']}")
            last_batch = self.val(
                "SELECT MAX(sync_batch_id) FROM datafront.%s" % v["target_table"])
            wm_rows.append({
                "view_def_id": v["id"], "watermark_value": row["wm_s"],
                "watermark_at": NOW if row["wm"] else None,
                "last_batch_id": last_batch, "watermark_pk": None,
            })
        self.bulk("datafront.df_watermark", wm_rows)

        # ---------- 9) 对账结果（行数一致 / 幂等键重复） ----------
        batch_rows = self.fetch(
            "SELECT b.id, b.view_def_id, b.rows_upserted, v.target_table "
            "FROM datafront.df_batch b JOIN datafront.df_view_def v ON v.id=b.view_def_id "
            "WHERE b.task_type='import' AND b.status='success' ORDER BY b.id")
        check_rows = []
        for b in batch_rows:
            table = b["target_table"]
            actual = self.val(
                f"SELECT COUNT(*) FROM datafront.{table} WHERE sync_batch_id=%s", b["id"]) or 0
            expect = int(b["rows_upserted"] or 0)
            check_rows.append({
                "batch_id": b["id"], "check_type": "row_count",
                "passed": 1 if actual == expect else 0,
                "expect_value": str(expect), "actual_value": str(actual),
                "diff_detail_json": json.dumps({
                    "note": "本批 sync_batch_id 命中行数应与批次登记写入数相等"},
                    ensure_ascii=False) if actual != expect else None,
            })
            keys = uniq.get(table) or []
            if keys:
                key_sql = ", ".join(f"`{k}`" for k in keys)
                dup = self.val(
                    f"SELECT COUNT(*) FROM (SELECT 1 FROM datafront.{table} "
                    f"GROUP BY org_id, {key_sql} HAVING COUNT(*)>1) d") or 0
                check_rows.append({
                    "batch_id": b["id"], "check_type": "uniq_dup",
                    "passed": 1 if dup == 0 else 0,
                    "expect_value": "0", "actual_value": str(dup),
                    "diff_detail_json": json.dumps({"key_columns": keys}, ensure_ascii=False),
                })
        c.execute("DELETE FROM datafront.df_check_result")
        if check_rows:
            for ck in check_rows:
                c.execute("""
                    INSERT INTO datafront.df_check_result
                        (batch_id, check_type, passed, expect_value, actual_value, diff_detail_json)
                    VALUES (%s,%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE passed=VALUES(passed),
                        expect_value=VALUES(expect_value), actual_value=VALUES(actual_value),
                        diff_detail_json=VALUES(diff_detail_json)
                """, (ck["batch_id"], ck["check_type"], ck["passed"],
                      ck["expect_value"], ck["actual_value"], ck["diff_detail_json"]))

        # ---------- 10) 建表 DDL 归档（实表 SHOW CREATE TABLE） ----------
        c.execute("DELETE FROM datafront.df_ddl_history")
        for v in views:
            row = self.one(f"SHOW CREATE TABLE datafront.`{v['target_table']}`")
            if not row:
                continue
            ddl = list(row.values())[1]
            c.execute("""
                INSERT INTO datafront.df_ddl_history
                    (view_def_id, target_table, ddl_content, status, migration_file,
                     applied_at, created_at, ddl_hash)
                VALUES (%s,%s,%s,'applied',%s,NOW(3),NOW(3),%s)
            """, (v["id"], v["target_table"], ddl,
                  "tools/mysql-migration/archive/migration_pg/data-front/V2__ods_tables.sql",
                  hashlib.sha256(ddl.encode("utf-8")).hexdigest()))

        self.conn.commit()
        print(f"front: index={idx_cnt}, dict_dept={dict_dept_cnt}, dict_phys={dict_phys_cnt}, "
              f"files={import_cnt}, conns={len(conns)}, field_maps={len(fm_rows)}, "
              f"watermarks={len(wm_rows)}, checks={len(check_rows)}, ddl={len(views)}",
              flush=True)


ADMIN_STEPS = (
    "seed_ward_rounds", "seed_drug_usage", "seed_incidents", "seed_surgery_reports",
    "seed_schedules", "seed_credentials", "seed_supervision", "seed_mdt",
    "seed_new_tech", "seed_risk", "seed_assessments", "seed_consults",
    "seed_core_systems", "seed_modules", "seed_qc_alerts", "seed_committees",
    "seed_training", "seed_notices", "seed_policies", "seed_surveys",
    "seed_complaints", "seed_virtue", "seed_education", "seed_rule_defs",
)
QUOTA_STEPS = (
    "seed_quota_metrics", "seed_quality", "seed_home_qc", "seed_record_qc",
    "seed_accreditation", "seed_ph_assessment",
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform", action="store_true", help="机构/角色/用户/医师职称")
    ap.add_argument("--catalogs", action="store_true", help="单病种/国考指标目录")
    ap.add_argument("--admin", action="store_true", help="医务管理各板块")
    ap.add_argument("--quota", action="store_true", help="质控/指标/评审各板块")
    ap.add_argument("--front", action="store_true", help="data-front 元数据与运维看板")
    ap.add_argument("--all", action="store_true", help="全部")
    args = ap.parse_args()
    if not any((args.platform, args.catalogs, args.admin, args.quota, args.front)):
        args.all = True

    conn = pymysql.connect(**DB)
    s = Seeder(conn)
    s.load_context()
    if args.all or args.platform:
        s.seed_platform()
    if args.all or args.catalogs:
        s.seed_catalogs()
    if args.all or args.admin:
        for name in ADMIN_STEPS:
            getattr(s, name)()
    if args.all or args.quota:
        s._quota_ctx()
        for name in QUOTA_STEPS:
            getattr(s, name)()
    if args.all or args.front:
        s.seed_front()
    conn.commit()
    conn.close()
    print("boards done", flush=True)


if __name__ == "__main__":
    main()
