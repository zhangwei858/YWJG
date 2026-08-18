#!/usr/bin/env python3
"""生成《YWJG数据对接接口规范.xlsx》（对外文档）。

以《艾登协作平台接口字段说明.xlsx》为基线，按 YWJG 平台需求裁剪变换：
1. 仅保留编目后（CHS）视图：CMS_V_BA_CHS / CMS_V_DIAG_CHS / CMS_V_OPER_CHS
2. 移除门诊 4 视图（CMS_V_MZ / MZ_DIAG / MZ_OPER / MZ_FY）
3. 新增封面「对接说明」sheet（架构/三键/增量/安全/对账）
4. 并入《DRG:DIP绩效对接字段.docx》2 个绩效回传接口（CMS_V_BRXX / CMS_V_KSZS）
5. YWJG 扩展（V1.1）：DICT_USER 扩展资质字段、CMS_V_BRXX 扩展 DRG 字段、
   新增 4 视图（院感 CMS_V_YG / 排班 CMS_V_SCHEDULE / 手术扩展 CMS_V_OPER_HG / 药品字典 CMS_V_DRUG_DDD）

用法：python3 docs/生成对外接口规范.py
输出：外部对接文档/YWJG数据对接接口规范.xlsx
"""
from pathlib import Path

import openpyxl
from docx import Document
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

ROOT = Path(__file__).resolve().parent.parent
SRC_XLSX = ROOT / "外部对接文档" / "艾登协作平台接⼝字段说明.xlsx"
SRC_DOCX = ROOT / "外部对接文档" / "DRG:DIP绩效对接字段.docx"
OUT_XLSX = ROOT / "外部对接文档" / "YWJG数据对接接口规范.xlsx"

# 艾登 sheet 名 → 我方 sheet 名（_CHS 仅编目后）
SHEET_RENAME = {
    "基本信息视图CMS_V_BA": "基本信息视图CMS_V_BA_CHS",
    "诊断视图CMS_V_DIAG": "诊断视图CMS_V_DIAG_CHS",
    "手术视图CMS_V_OPER": "手术视图CMS_V_OPER_CHS",
}
# 跳过的门诊 sheet
SKIP_SHEETS = {"门诊患者基本信息CMS_V_MZ", "门诊患者诊断CMS_V_MZ_DIAG",
               "门诊患者手术CMS_V_MZ_OPER", "门诊收费明细CMS_V_MZ_FY"}
# _CHS sheet 末尾追加的约定说明
CHS_NOTES = {
    "基本信息视图CMS_V_BA_CHS": "【YWJG约定】本平台仅需编目后视图 CMS_V_BA_CHS 一套，无需提供编目前视图 CMS_V_BA",
    "诊断视图CMS_V_DIAG_CHS": "【YWJG约定】本平台仅需编目后视图 CMS_V_DIAG_CHS 一套，无需提供编目前视图 CMS_V_DIAG",
    "手术视图CMS_V_OPER_CHS": "【YWJG约定】本平台仅需编目后视图 CMS_V_OPER_CHS 一套，无需提供编目前视图 CMS_V_OPER",
}

# ---- YWJG 扩展（V1.1）----

# DICT_USER 追加的资质字段（HIS 人事/医师档案可提供）
DICT_USER_EXTRA = [
    ("ZC", "varchar(50)", "N", "职称：住院医师/主治医师/副主任医师/主任医师"),
    ("ZCFL", "varchar(20)", "N", "职称类别：临床/中医/口腔/公共卫生"),
    ("ZYZS", "varchar(50)", "N", "执业医师资格证书编号"),
    ("ZYLB", "varchar(20)", "N", "执业类别：临床/中医/口腔/公共卫生"),
    ("ZYFW", "varchar(100)", "N", "执业范围：内科专业/外科专业等"),
    ("ZYZSYXQ", "datetime", "N", "执业证书有效期至 yyyy-MM-dd（资质到期预警用，如无可不填）"),
    ("ZZZT", "varchar(10)", "N", "在职状态：1-在职 2-离职 3-退休 4-返聘"),
]

# CMS_V_BRXX 追加的 DRG 口径字段（DRG 付费地区填写）
BRXX_DRG_EXTRA = [
    ("drgdm", "DRG病组代码", "nvarchar(30)", "【YWJG新增】DRG 付费病例填写（医保 DRG 细分组器结果）"),
    ("drgmc", "DRG病组名称", "nvarchar(200)", "【YWJG新增】DRG 付费病例填写"),
    ("drgqz", "DRG权重", "decimal(18,4)", "【YWJG新增】DRG 付费病例填写"),
    ("drgfl", "DRG费率", "decimal(18,4)", "【YWJG新增】DRG 付费病例填写（元/权重）"),
    ("drgzfje", "DRG支付金额(元)", "decimal(18,2)", "【YWJG新增】DRG 付费病例填写（权重×费率）"),
]

# 新增视图（header 与 HIS 视图一致：字段名/类型/是否必填/备注）
NEW_VIEW_HEADER = ("字段名", "类型", "是否必填", "备注")

NEW_VIEWS = {
    "院感事件视图CMS_V_YG": {
        "rows": [
            ("RELATION_FIELD", "varchar(100)", "Y", "单次住院唯一标识，与病案主表关联"),
            ("UNIQ_FIELD", "varchar(100)", "Y", "排重字段（唯一标识）"),
            ("UPDATE_DATE", "datetime", "Y", "最后修改时间，增量拉取水位"),
            ("YGBH", "varchar(50)", "Y", "院感事件编号"),
            ("YGBZ", "number(1)", "Y", "医院感染判定：1-是 0-否"),
            ("YGRQ", "datetime", "N", "感染日期 yyyy-MM-dd HH:mm:ss"),
            ("BGRQ", "datetime", "N", "报告日期 yyyy-MM-dd HH:mm:ss"),
            ("GBBM", "varchar(50)", "N", "感染部位编码，推荐 CV02.10.0022 医院感染部位代码"),
            ("GBMC", "varchar(100)", "N", "感染部位名称"),
            ("BWYXBJ", "number(1)", "N", "病原学送检标志：1-送检 0-未送检"),
            ("BYTMC", "varchar(200)", "N", "病原体名称（送检阳性结果）"),
            ("QRXJBJ", "number(1)", "N", "侵入性操作标志：1-有 0-无"),
        ],
        "note": "【YWJG新增视图】数据来源院感监测系统（经 HIS 中间库）；按住院病例上报院感事件，用于院感发生率类质量指标",
    },
    "排班视图CMS_V_SCHEDULE": {
        "rows": [
            ("UNIQ_FIELD", "varchar(100)", "Y", "排重字段（唯一标识）"),
            ("UPDATE_DATE", "datetime", "Y", "最后修改时间，增量拉取水位"),
            ("KSDM", "varchar(50)", "Y", "科室代码，与 DICT_DEPT.KSDM 一致"),
            ("KSMC", "varchar(100)", "Y", "科室名称"),
            ("YSDM", "varchar(50)", "Y", "医师代码，与 DICT_USER.YSDM 一致"),
            ("YSMC", "varchar(100)", "Y", "医师名称"),
            ("BCRQ", "varchar(10)", "Y", "排班日期 yyyy-MM-dd"),
            ("BCDM", "varchar(10)", "Y", "班次代码：1-白班 2-夜班 3-下夜班 4-休息等（建议填写医院原值域）"),
            ("BCMC", "varchar(50)", "Y", "班次名称"),
        ],
        "note": "【YWJG新增视图】数据来源 HIS 排班模块；用于医政排班管理与值班统计",
    },
    "手术扩展视图CMS_V_OPER_HG": {
        "rows": [
            ("RELATION_FIELD", "varchar(100)", "Y", "单次住院唯一标识，与病案主表关联"),
            ("UNIQ_FIELD", "varchar(100)", "Y", "排重字段（唯一标识）"),
            ("UPDATE_DATE", "datetime", "Y", "最后修改时间，增量拉取水位"),
            ("OPER_SEQ", "varchar(1)", "Y", "手术顺位，与 CMS_V_OPER_CHS.OPER_SEQ 对应"),
            ("SSQZD", "varchar(200)", "N", "术前诊断"),
            ("SSHZD", "varchar(200)", "N", "术后诊断（含术后病理诊断）"),
            ("ASA", "varchar(10)", "N", "ASA 麻醉分级：I-V，急症加 E"),
            ("CXL", "number(7,2)", "N", "出血量（ml）"),
            ("SXL", "number(7,2)", "N", "输血量（ml）"),
            ("YFBJ", "number(1)", "N", "术前预防用抗菌药物标志：1-是 0-否"),
            ("YFYP", "varchar(200)", "N", "预防用药名称"),
            ("YFSJ", "datetime", "N", "预防用药时间（切皮前 30 分钟判定用）"),
        ],
        "note": "【YWJG新增视图】数据来源手麻系统；与 CMS_V_OPER_CHS 按 RELATION_FIELD+OPER_SEQ 关联，用于手术安全与抗菌药物管理分析",
    },
    "药品字典视图CMS_V_DRUG_DDD": {
        "rows": [
            ("YPBM", "varchar(50)", "Y", "药品编码，与 CMS_V_YZ 医嘱药品编码一致"),
            ("YPMC", "varchar(200)", "Y", "药品名称"),
            ("UPDATE_DATE", "datetime", "Y", "最后修改时间，增量拉取水位"),
            ("JX", "varchar(50)", "N", "剂型"),
            ("GG", "varchar(100)", "N", "规格"),
            ("JNTF", "varchar(50)", "N", "给药途径：口服/静脉滴注等"),
            ("SFKSS", "number(1)", "Y", "是否抗菌药物：1-是 0-否"),
            ("DDD", "decimal(18,4)", "N", "DDD 值（WHO ATC 目录约定日剂量）"),
            ("DDDDW", "varchar(20)", "N", "DDD 单位：g/mg 等"),
            ("ATC", "varchar(50)", "N", "ATC 编码"),
        ],
        "note": "【YWJG新增视图】数据来源 HIS 药品字典；用于抗菌药物使用强度（DDD）计算，DDD 值按 WHO ATC 目录维护",
    },
}

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
NOTE_FONT = Font(bold=True, color="C00000", size=11)
TITLE_FONT = Font(bold=True, size=14, color="1F4E79")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(vertical="center", wrap_text=True)

COVER_LINES = [
    ("title", "YWJG 医保病案协作平台 数据对接接口规范"),
    ("meta", "版本：V1.1    发布日期：2026-08-18    编制：YWJG 平台组"),
    ("h", "一、对接模式"),
    ("p", "医院侧（HIS/EMR/LIS/PACS/病理/ICU/输血等）按本规范创建只读视图或中间库表，"),
    ("p", "YWJG 平台通过定时任务增量拉取，统一落地至平台贴源层（dataresult schema），"),
    ("p", "平台各业务模块（DRG/DIP 分析、质量控制、医政管理）从贴源层取数计算。"),
    ("p", "医院原始数据只需对接一次，后续新增分析需求由平台侧扩展，不再额外要求源系统改造。"),
    ("h", "二、通用机制（三键体系）"),
    ("p", "1. UNIQ_FIELD：源系统排重唯一键（自增 ID 或唯一键拼接），用于平台幂等入库。"),
    ("p", "2. RELATION_FIELD：单次住院唯一标识（住院流水号/就诊流水号/病案号+住院次数），"),
    ("p", "   所有住院相关视图必须携带，用于病案主线关联。"),
    ("p", "3. PATIENT_ID + VISIT_ID：双主键厂商（如中联、天健）必填，作为 RELATION_FIELD 的兜底关联。"),
    ("h", "三、增量与频率"),
    ("p", "1. 各视图必须包含 UPDATE_DATE（最后修改时间）字段，平台按 UPDATE_DATE 水位增量拉取。"),
    ("p", "2. 视图须能同时返回『前一天新出院』与『前一天被修改的历史病案』两类增量数据。"),
    ("p", "3. 常规频率：每日凌晨批量；在院列表（CMS_V_BA_INDEX / CMS_V_BALB）可按小时级轮询。"),
    ("p", "4. 源侧撤销数据（退结算/退费）不物理删除，通过状态字段标记，平台按撤销处理。"),
    ("h", "四、源侧索引要求（硬性）"),
    ("p", "1. 每个视图对 UPDATE_DATE 建倒序索引；对 UNIQ_FIELD、RELATION_FIELD 建索引。"),
    ("p", "2. 费用明细（CMS_V_FY）等大表视图需支持分页拉取（ORDER BY UPDATE_DATE + LIMIT）。"),
    ("h", "五、数据安全"),
    ("p", "1. 身份证号、联系电话等敏感字段进入平台后即 AES-256 加密存储，展示层脱敏。"),
    ("p", "2. 对接账号仅授予上述视图的 SELECT 权限，禁止开放基表与其他 schema。"),
    ("p", "3. 视图创建在独立中间库/中间 schema，与生产业务库隔离。"),
    ("h", "六、对账机制"),
    ("p", "平台每批次自动对账，异常自动告警并出具差额清单，请医院信息科配合核对："),
    ("p", "1. 行数对账：批次拉取行数 = 源侧水位窗口内 COUNT。"),
    ("p", "2. 费用三方对账：首页总费用 ≈ 费用汇总视图(0001) ≈ 费用明细汇总（未退费）。"),
    ("p", "3. 必填率：标注 Y 的字段按月统计空值率，纳入数据质量报告。"),
    ("h", "七、本规范相对艾登基线的裁剪与扩展说明"),
    ("p", "1. 病案基本/诊断/手术三视图仅需提供【编目后】（_CHS）一套，编目前视图无需提供。"),
    ("p", "2. 门诊类视图（CMS_V_MZ / MZ_DIAG / MZ_OPER / MZ_FY）本平台暂不接入，无需创建。"),
    ("p", "3. 绩效回传 2 接口（CMS_V_BRXX / CMS_V_KSZS）为 DRG/DIP 平台→本平台方向，见末尾两个 sheet。"),
    ("p", "4. DICT_USER 在艾登基线上扩展 7 个资质字段（ZC/ZCFL/ZYZS/ZYLB/ZYFW/ZYZSYXQ/ZZZT），见该 sheet 红色标注行。"),
    ("p", "5. CMS_V_BRXX 扩展 5 个 DRG 口径字段（drgdm/drgmc/drgqz/drgfl/drgzfje），DRG 付费地区填写。"),
    ("p", "6. 新增 4 个视图：院感事件 CMS_V_YG、排班 CMS_V_SCHEDULE、手术扩展 CMS_V_OPER_HG、"),
    ("p", "   药品字典 CMS_V_DRUG_DDD（数据分别来自院感监测/HIS 排班/手麻系统/药品字典，均经 HIS 中间库提供）。"),
    ("h", "八、版本记录"),
    ("p", "V1.1（2026-08-18）：DICT_USER 扩展资质字段；CMS_V_BRXX 扩展 DRG 口径字段；新增院感/排班/手术扩展/药品字典（DDD）4 视图。"),
    ("p", "V1.0（2026-08-18）：以艾登协接口字段规范为基线裁剪生成，移除门诊视图、仅保留 CHS 编目后视图，并入绩效回传接口。"),
]


def style_header_row(ws, row_idx, max_col):
    for c in range(1, max_col + 1):
        cell = ws.cell(row=row_idx, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.border = BORDER
        cell.alignment = WRAP


def write_cover(wb):
    ws = wb.create_sheet("对接说明", 0)
    ws.sheet_properties.tabColor = "1F4E79"
    r = 1
    for kind, text in COVER_LINES:
        cell = ws.cell(row=r, column=1, value=text)
        if kind == "title":
            cell.font = TITLE_FONT
        elif kind == "meta":
            cell.font = Font(size=10, color="808080")
        elif kind == "h":
            cell.font = Font(bold=True, size=12, color="1F4E79")
        else:
            cell.font = Font(size=11)
        r += 1
    ws.column_dimensions["A"].width = 110


def copy_view_sheet(wb, src_ws):
    name = SHEET_RENAME.get(src_ws.title, src_ws.title)
    ws = wb.create_sheet(name)
    rows = []
    for row in src_ws.iter_rows(values_only=True):
        vals = list(row)
        while vals and (vals[-1] is None or str(vals[-1]).strip() == ""):
            vals.pop()
        if vals:
            rows.append(vals)
    for r_i, vals in enumerate(rows, start=1):
        for c_i, v in enumerate(vals, start=1):
            cell = ws.cell(row=r_i, column=c_i, value=v)
            cell.border = BORDER
            cell.alignment = WRAP
        if r_i == 1:
            style_header_row(ws, 1, len(vals))
            ws.freeze_panes = "A2"
    if name in CHS_NOTES:
        r = ws.max_row + 2
        cell = ws.cell(row=r, column=1, value=CHS_NOTES[name])
        cell.font = NOTE_FONT
    for col, w in zip("ABCDEFG", (28, 22, 18, 12, 70, 20, 18)):
        ws.column_dimensions[col].width = w
    return name


def write_perf_sheet(wb, title, rows, note_rows):
    ws = wb.create_sheet(title)
    for r_i, vals in enumerate(rows, start=1):
        for c_i, v in enumerate(vals, start=1):
            cell = ws.cell(row=r_i, column=c_i, value=v)
            cell.border = BORDER
            cell.alignment = WRAP
        if r_i == 1:
            style_header_row(ws, 1, len(vals))
            ws.freeze_panes = "A2"
    r = ws.max_row + 2
    for note in note_rows:
        cell = ws.cell(row=r, column=1, value=note)
        cell.font = NOTE_FONT
        r += 1
    for col, w in zip("ABCDE", (18, 26, 18, 60, 40)):
        ws.column_dimensions[col].width = w


def write_new_view_sheet(wb, title, rows, note):
    """写入 YWJG 新增视图 sheet（标准 4 列表头）。"""
    ws = wb.create_sheet(title)
    data = [list(NEW_VIEW_HEADER)] + [list(r) for r in rows]
    for r_i, vals in enumerate(data, start=1):
        for c_i, v in enumerate(vals, start=1):
            cell = ws.cell(row=r_i, column=c_i, value=v)
            cell.border = BORDER
            cell.alignment = WRAP
        if r_i == 1:
            style_header_row(ws, 1, len(vals))
            ws.freeze_panes = "A2"
    cell = ws.cell(row=ws.max_row + 2, column=1, value=note)
    cell.font = NOTE_FONT
    for col, w in zip("ABCD", (28, 20, 12, 70)):
        ws.column_dimensions[col].width = w


def append_extra_fields(ws, extra_rows, note):
    """向已复制的视图 sheet 追加 YWJG 扩展字段行（红色字体标注）。"""
    header_len = 0
    for c in range(1, ws.max_column + 1):
        if ws.cell(row=1, column=c).value:
            header_len = c
    r = ws.max_row
    while r > 1 and ws.cell(row=r, column=1).value in (None, ""):
        r -= 1
    r += 2
    cell = ws.cell(row=r, column=1, value=note)
    cell.font = NOTE_FONT
    r += 1
    for row_vals in extra_rows:
        vals = list(row_vals[:header_len])
        vals += [""] * (header_len - len(vals))
        for c_i, v in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c_i, value=v if v != "" else None)
            cell.border = BORDER
            cell.alignment = WRAP
            cell.font = Font(color="C00000", size=11)
        r += 1


def main():
    src_wb = openpyxl.load_workbook(SRC_XLSX, read_only=True, data_only=True)
    out_wb = openpyxl.Workbook()
    out_wb.remove(out_wb.active)

    write_cover(out_wb)
    kept, skipped, renamed = [], [], []
    for ws in src_wb.worksheets:
        if ws.title in SKIP_SHEETS:
            skipped.append(ws.title)
            continue
        new_name = copy_view_sheet(out_wb, ws)
        kept.append(new_name)
        if new_name != ws.title:
            renamed.append(f"{ws.title} → {new_name}")
    src_wb.close()

    # YWJG 扩展 V1.1
    # 1) DICT_USER 追加资质字段
    append_extra_fields(
        out_wb["DICT_USER"], DICT_USER_EXTRA,
        "【YWJG新增字段】以下资质字段由 HIS 医师档案/人事接口提供（红色行为新增）",
    )
    # 2) 新增 4 视图（置于绩效回传之前）
    for title, spec in NEW_VIEWS.items():
        write_new_view_sheet(out_wb, title, spec["rows"], spec["note"])

    # 绩效回传 2 接口（docx 表格）
    doc = Document(SRC_DOCX)
    t1, t2 = doc.tables[0], doc.tables[1]

    def tbl_rows(tbl):
        return [[c.text.strip() for c in row.cells] for row in tbl.rows]

    brxx_rows = tbl_rows(t1) + [list(r) for r in BRXX_DRG_EXTRA]

    write_perf_sheet(
        out_wb, "绩效回传-CMS_V_BRXX",
        brxx_rows,
        [
            "【接口方向】DRG/DIP 绩效平台 → YWJG 平台（病例级绩效结果，按月/按批次回传）",
            "【关联键】bah + jzh 对应病案号 + 就诊流水（RELATION_FIELD）",
            "【勘误】源文档『重度 zd』与『中度 zd』两列物理列名重复（均为 zd），交付前需绩效平台方确认实际列名",
        ],
    )
    write_perf_sheet(
        out_wb, "绩效回传-CMS_V_KSZS",
        tbl_rows(t2),
        [
            "【接口方向】DRG/DIP 绩效平台 → YWJG 平台（科室月度指数，按月回传）",
            "【关联键】ksbm 对应 HIS 科室编码（DICT_DEPT.KSDM）",
            "【注意】源文档 ksbm/ks 类型拼写为 navrcahr(30)，按 nvarchar(30) 理解",
        ],
    )

    out_wb.save(OUT_XLSX)
    print(f"OK: {OUT_XLSX}")
    print(f"视图 sheet：{len(kept)} 个（艾登裁剪）+ 新增 {len(NEW_VIEWS)} 个 + 封面 1 个 + 绩效回传 2 个")
    print("改名（仅 CHS）：" + "；".join(renamed))
    print("跳过门诊 sheet：" + "；".join(skipped))


if __name__ == "__main__":
    main()
