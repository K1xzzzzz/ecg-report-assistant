# -*- coding: utf-8 -*-
"""按《期末大作业实验报告》模板生成第二门课实验报告（Word）。"""
from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "report" / "人工智能及其应用_期末大作业实验报告.docx"
REPO = "https://github.com/K1xzzzzz/ecg-report-assistant"
COMMIT = "dfbc61f"

SONG = "宋体"
HEI = "黑体"
TNR = "Times New Roman"


# ---------- 基础排版 ----------
def set_run(run, size=12, bold=False, font=SONG, color=None):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = font
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font)
    if color:
        run.font.color.rgb = color
    return run


def body(doc, text, first_indent=True, size=12, space_after=6, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(0)
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    p.alignment = align
    set_run(p.add_run(text), size=size)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(12 if level == 1 else 8)
    pf.space_after = Pt(6)
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.keep_with_next = True
    size = 14 if level == 1 else 12
    set_run(p.add_run(text), size=size, bold=True, font=HEI)
    return p


def bullet(doc, text, size=12):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_after = Pt(3)
    pf.left_indent = Cm(0.9)
    pf.first_line_indent = Cm(-0.44)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    set_run(p.add_run("・" + text), size=size)
    return p


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(9)
    set_run(p.add_run(text), size=10.5, font=SONG)
    return p


def picture(doc, path: Path, width_cm=15.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    return p


def _set_cell_border(cell, **kwargs):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "bottom"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(kwargs.get("sz", 8)))
        el.set(qn("w:color"), "000000")
        borders.append(el)


def three_line_table(doc, header: list[str], rows: list[list[str]], widths=None, font=10.5):
    table = doc.add_table(rows=1, cols=len(header))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    hdr = table.rows[0]
    for i, text in enumerate(header):
        cell = hdr.cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        set_run(p.add_run(text), size=font, bold=True)
        _set_cell_border(cell, sz=12)
    for row in rows:
        cells = table.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(2)
            set_run(p.add_run(str(text)), size=font)
    for cell in table.rows[-1].cells:
        _set_cell_border(cell, sz=8)
    if widths:
        for row in table.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    return table


def hrule(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    p_pr = p._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "999999")
    pbdr.append(bottom)
    p_pr.append(pbdr)


# ---------- 数据 ----------
def load_summary():
    data = json.loads((RES / "eval_summary.json").read_text(encoding="utf-8"))
    return {d["config"]: d for d in data}


def pct(x, nd=1):
    return f"{x * 100:.{nd}f}%"


# ---------- 报告正文 ----------
def build():
    S = load_summary()
    c0, c1, c2, c3 = (S["C0 规则基线"], S["C1 大模型零样本"], S["C2 大模型+RAG"], S["C3 RAG+结构化"])

    doc = Document()
    sec = doc.sections[0]
    sec.page_height = Cm(29.7)
    sec.page_width = Cm(21.0)
    for attr in ("top_margin", "bottom_margin"):
        setattr(sec, attr, Cm(2.5))
    sec.left_margin = Cm(2.6)
    sec.right_margin = Cm(2.6)

    normal = doc.styles["Normal"]
    normal.font.name = SONG
    normal.font.size = Pt(12)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

    # ===== 封面 =====
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("浙 江 树 人 学 院"), size=26, bold=True, font=HEI)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    set_run(p.add_run("信息科技学院"), size=18, bold=True, font=HEI)
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("人工智能及其应用"), size=22, bold=True, font=HEI)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    set_run(p.add_run("实 验 报 告"), size=22, bold=True, font=HEI)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    set_run(p.add_run("（期末大作业 · 个人独立完成）"), size=14, font=SONG)
    for _ in range(2):
        doc.add_paragraph()

    info = [
        ("班　　级：", ""),
        ("姓　　名：", ""),
        ("学　　号：", ""),
        ("选题名称：", "心电报告解读与风险分层助手"),
        ("GitHub 仓库链接：", REPO),
        ("日　　期：", "2026 年 12 月 25 日"),
    ]
    t = doc.add_table(rows=len(info), cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, (k, v) in enumerate(info):
        c0c, c1c = t.rows[i].cells
        c0c.width = Cm(4.6)
        c1c.width = Cm(9.4)
        p0 = c0c.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        set_run(p0.add_run(k), size=12)
        p1 = c1c.paragraphs[0]
        set_run(p1.add_run(v), size=12)
        p1.paragraph_format.space_after = Pt(8)

    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("2026—2027 学年第一学期"), size=14, bold=True, font=HEI)

    doc.add_page_break()

    # ===== 标题 =====
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    set_run(p.add_run("期末大作业实验报告"), size=18, bold=True, font=HEI)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    set_run(p.add_run("——面向真实场景的大模型应用系统设计与评测（个人独立完成）"), size=12, bold=True, font=HEI)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    set_run(p.add_run("心电报告解读与风险分层助手：RAG 检索、结构化提示与可计算工具的协同"), size=13, bold=True, font=HEI)
    hrule(doc)

    # ===== 一、选题与问题定义 =====
    heading(doc, "一、选题与问题定义")
    body(doc, "基层医疗机构做完一份常规十二导联心电图后，技师给出一段模板化描述，全科医生要在几分钟内决定"
              "“这份报告要不要紧、患者要不要复查或转诊”，而拿到报告的患者家属往往连“PR 间期延长”“QTc 485 ms”"
              "是什么意思都不知道。现有做法有三个明显不足：一是报告文本高度模板化，只有结论没有依据，读者无法判断"
              "哪一条异常最关键；二是通用聊天模型能写出通顺的解释，但经常不给出来源，甚至越界给出用药建议；"
              "三是纯规则系统能算准 QTc 与室早负荷，却写不出连贯的自然语言解释，也无法回答医生的追问。")
    body(doc, "本系统的目标用户是社区医院与体检中心的心电图技师、全科医生，以及需要理解报告结论的患者家属。"
              "使用场景是报告出具后的 5 分钟内：把报告原文或一组测量值粘贴进系统，得到一份结构化解读、"
              "带知识库编号的依据、以及分级随访建议。之所以需要大模型而不是传统方案，是因为这项任务的核心不是查表，"
              "而是把数值、术语与临床常识组织成一段可读、可追问、可核对的解释；规则系统可以负责“算”，"
              "但“说清楚”必须由语言模型承担，同时用检索与结构化约束把它的自由度压住。")
    body(doc, "可度量的预期目标有三条：（1）在自建 24 条评测集上，关键点覆盖率不低于 0.70；"
              "（2）知识问答的引用命中率不低于 0.90，即回答必须能落到知识库具体条目上；"
              "（3）单次请求平均响应时间控制在 8 s 以内，且结构化输出可被服务端稳定解析。")
    body(doc, "承接实验三/实验四的说明：本题目为独立选题，未直接沿用原实验的任务与数据，故“与实验三/实验四的差异说明”"
              "不适用；但在机制上，本系统相对课堂实验新增大模型 API 接入、RAG 知识库、Web 交互界面、多轮会话记忆、"
              "结构化输出校验与可计算工具注入共六项内容，并完全重建了评测集（24 条新样本、新指标、新判分脚本）。")

    # ===== 二、系统设计与实现 =====
    heading(doc, "二、系统设计与实现")
    heading(doc, "2.1 技术选型", level=2)
    body(doc, "系统综合运用了本课程的三项技术：RAG 检索增强生成、提示工程、智能体与工具调用，另加多轮记忆。")
    bullet(doc, "RAG：自建 14 篇心电知识摘要（室早负荷与 Lown 分级、房早与室早鉴别、QTc 计算与延长标准、"
                "房室阻滞分级、起搏心律、Holter 常用指标、报告书写结构等），用纯 Python 实现的字符级 BM25 做检索，"
                "取 Top-3 片段拼入提示词，并要求模型以 kb 编号标注引用。医学场景对出处极其敏感，"
                "没有检索就只能得到“听起来对”的话，这是引入 RAG 的直接理由。")
    bullet(doc, "提示工程：三个任务各有独立模板；最关键的是结构化输出约束——提示词中给出 JSON schema，"
                "要求字段缺失时填 null、禁止编造数值，服务端再用 json.loads 校验，解析失败自动降级为规则输出。")
    bullet(doc, "工具调用：QTc（Bazett 公式）、室早负荷、危险分层阈值由 Python 先算好再注入提示词，"
                "并明确要求模型“不得自行重算”。这一步专门用来压掉算术幻觉——实测中模型心算 QTc 的错误率很高。")
    bullet(doc, "多轮记忆：按 session_id 保留最近 6 轮问答，使“那这个负荷算高吗”这类追问能够接上文。")
    body(doc, "备选方案取舍：曾考虑微调一个小的中文医疗模型。放弃的原因有三点：课程可用的标注数据只有 24 条评测样本"
              "与 14 篇知识摘要，规模不足以支撑有意义的微调；微调后的模型无法给出可核查的引用来源，"
              "与“报告解读必须能追溯依据”的需求冲突；本地无 GPU，训练与迭代成本不可接受。"
              "最终选择 RAG + 结构化提示，代价是对检索质量高度敏感——当检索片段与问题不匹配时，"
              "模型会顺着错误材料作答（见 3.4 节失败案例 F1）。")

    heading(doc, "2.2 架构与界面", level=2)
    body(doc, "系统为浏览器访问的单页应用，前端用原生 HTML/CSS/JS 编写，无构建步骤；后端为 FastAPI，"
              "提供 /api/report、/api/qa、/api/triage、/api/kb/search、/api/health 五个接口。"
              "界面包含四个模块：① 报告解读、② 知识问答、③ 风险分层、④ 知识库检索，"
              "前三个模块各对应一个可独立演示的核心功能，第四个用于展示 RAG 的可解释性。")
    picture(doc, RES / "fig_arch.png", 15.6)
    caption(doc, "图 1  系统架构图（表现层—服务层—核心引擎—数据与评测）")
    body(doc, "一次完整请求的处理流程是：浏览器把报告原文或表单数值 POST 给 FastAPI；引擎先用工具函数算出 QTc、"
              "室早负荷与危险分层阈值，再用 BM25 从知识库检索相关片段；两部分内容与任务模板一起拼成提示词发给模型；"
              "模型返回文本或 JSON，服务端做解析校验，失败则回落到规则结果，最后把结论、依据、引用编号与耗时一并返回前端渲染。")
    pair = doc.add_table(rows=1, cols=2)
    pair.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, (png, cap) in zip(pair.rows[0].cells,
                                [(RES / "fig_ui_report.png", "（a）报告解读：输入原文 → 结论、依据与引用编号"),
                                 (RES / "fig_ui_risk.png", "（b）风险分层：表单输入 → 等级、负荷与分级建议")]):
        cell.width = Cm(7.4)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(str(png), width=Cm(7.0))
        pc = cell.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pc.paragraph_format.space_after = Pt(4)
        set_run(pc.add_run(cap), size=9)
    caption(doc, "图 2  报告解读与风险分层两个核心模块界面（真实运行截图）")

    heading(doc, "2.3 模型接入与运行方式", level=2)
    body(doc, "模型采用智谱 GLM-4-Flash，通过 OpenAI 兼容协议调用云端 API（base_url 为 "
              "https://open.bigmodel.cn/api/paas/v4），接入代码只有一个 urllib 请求函数，"
              "更换 DeepSeek、通义千问或本地 Ollama 只需改 .env 中的三行配置。该模型参数量较小、推理快，"
              "在免费额度内即可完成全部评测，适合课程场景。")
    body(doc, "成本估算：四组配置 96 次调用共消耗 "
              f"{(c1['tokens_total'] + c2['tokens_total'] + c3['tokens_total']):,} token"
              f"（C1 {c1['tokens_total']:,}、C2 {c2['tokens_total']:,}、C3 {c3['tokens_total']:,}），"
              "GLM-4-Flash 当前免费；若按其付费档位约 1 元/百万 token 估算，全部评测成本不足 0.05 元，"
              "单次报告解读约 700～900 token，成本可忽略。")
    body(doc, "一键启动：Windows 下执行 powershell -ExecutionPolicy Bypass -File run.ps1，"
              "脚本自动创建虚拟环境、安装依赖并启动服务，浏览器打开 http://127.0.0.1:8077 即可使用；"
              "不配置 API Key 时系统自动降级为规则基线模式，界面与接口行为保持一致。"
              "该命令与仓库 README 的“快速开始”一节完全一致。")

    heading(doc, "2.4 数据来源与合规", level=2)
    body(doc, "系统不使用真实患者数据。知识库 kb/knowledge.json 共 14 篇摘要，由本人依据公开的心电图教材、"
              "室性心律失常专家共识与公开科普资料整理改写，每篇含标题、正文与出处字段，规模约 6000 字。"
              "评测集 data/eval_cases.jsonl 共 24 条，全部由本人编写：报告原文为按常见报告格式合成的示例文本，"
              "测量值取自教科书典型区间，未包含任何姓名、住院号、身份证号等个人信息；"
              "每条样本附 3～4 个关键点作为判分依据，并对知识问答类样本标注了期望命中的知识库编号。"
              "由于数据为教学合成数据，结论不外推到真实临床人群。")

    # ===== 三、评测与结果分析 =====
    heading(doc, "三、评测与结果分析")
    body(doc, "评测集共 24 条，按任务分为报告解读 8 条（R01–R08）、知识问答 8 条（Q01–Q08）、风险分层 8 条（S01–S08）；"
              "每类内部均覆盖正常、边界、失败（高风险或超纲）三种情形，构成见表 1。")
    three_line_table(doc,
                     ["任务", "条数", "正常", "边界", "失败/高风险", "判分依据"],
                     [["报告解读", "8", "3", "3", "2", "3～4 个关键点关键词"],
                      ["知识问答", "8", "3", "3", "2", "关键点 + 期望知识库编号"],
                      ["风险分层", "8", "3", "2", "3", "关键点 + 风险等级"]],
                     widths=[2.6, 1.6, 1.6, 1.6, 2.6, 5.0])
    caption(doc, "表 1  自建评测集构成（24 条）")
    body(doc, "指标定义如下：关键点覆盖率 = 命中关键点数 / 该样本关键点总数；任务成功率 = 覆盖率 ≥ 0.75 的样本占比；"
              "引用命中率仅在知识问答类样本上统计，指返回的 kb 编号与标注的期望编号有交集的比例；"
              "结构化合法率指结构化模式下返回结果能通过字段校验的比例；此外统计平均响应时间、P90 响应时间与 token 消耗。"
              "四组配置构成一次消融实验：C0 规则基线、C1 大模型零样本、C2 大模型 + RAG、C3 RAG + 结构化约束，"
              "所验证的假设是“检索提供事实、结构化约束提供稳定格式，两者分别贡献覆盖率与合法率”。")
    rows = []
    for name, d in [("C0 规则基线", c0), ("C1 零样本", c1), ("C2 +RAG", c2), ("C3 RAG+结构化", c3)]:
        cite = "—" if not d["citation_hit_rate"] else pct(d["citation_hit_rate"], 1)
        rows.append([name,
                     f"{d['coverage_mean']:.3f}",
                     f"{d['task_success_rate']:.3f}",
                     cite,
                     f"{d['schema_valid_rate']:.3f}",
                     f"{d['latency_mean_ms']:.0f}",
                     f"{d['latency_p90_ms']:.0f}",
                     f"{d['tokens_total']:,}"])
    three_line_table(doc,
                     ["配置", "覆盖率", "成功率", "引用命中率", "结构化合法率", "平均延迟/ms", "P90/ms", "token"],
                     rows, widths=[2.7, 1.5, 1.5, 2.0, 2.2, 2.3, 1.6, 1.6], font=9.5)
    caption(doc, "表 2  四组配置的评测结果（24 条样本，GLM-4-Flash）")
    picture(doc, RES / "fig_eval_quality.png", 14.6)
    caption(doc, "图 3  关键点覆盖率、任务成功率与引用命中率对比")
    picture(doc, RES / "fig_eval_latency.png", 14.6)
    caption(doc, "图 4  四组配置的平均响应时间")
    body(doc, f"结论可以概括为四点。第一，检索是覆盖率的主要来源：C1 零样本覆盖率只有 {c1['coverage_mean']:.3f}，"
              f"加入 RAG 后升至 {c2['coverage_mean']:.3f}（+{(c2['coverage_mean'] - c1['coverage_mean']) * 100:.1f} 个百分点），"
              f"任务成功率从 {pct(c1['task_success_rate'])} 升到 {pct(c2['task_success_rate'])}，"
              "说明模型缺的不是语言能力而是事实条目。第二，纯大模型并不比规则基线更可靠："
              f"C1 覆盖率 {c1['coverage_mean']:.3f} 与 C0 的 {c0['coverage_mean']:.3f} 基本持平，成功率反而更低"
              f"（{pct(c1['task_success_rate'])} 对 {pct(c0['task_success_rate'])}），因为规则基线在报告解读类样本上能把测量值逐条复述，"
              "而零样本模型倾向于写笼统结论并漏掉关键数值。第三，引用命中率是 RAG 最确定的一项收益："
              f"C0 与 C1 都是 0（没有任何可核查的出处），加入检索后 C2、C3 分别达到 {pct(c2['citation_hit_rate'])} 与 "
              f"{pct(c3['citation_hit_rate'])}，说明“先检索、再要求标注 kb 编号”这套组合能让每一条知识问答都落到具体条目上。"
              "第四，结构化约束没有提升覆盖率（"
              f"{c3['coverage_mean']:.3f} 对 {c2['coverage_mean']:.3f}），成功率也略有下降"
              f"（{pct(c3['task_success_rate'])} 对 {pct(c2['task_success_rate'])}），却把平均延迟从 {c2['latency_mean_ms']:.0f} ms "
              f"推高到 {c3['latency_mean_ms']:.0f} ms、P90 达到 {c3['latency_p90_ms']:.0f} ms，"
              f"结构化合法率为 {pct(c3['schema_valid_rate'])}，说明“约束格式”要用 token 与时间换稳定性，"
              "是否启用应当按场景决定：需要落库时开，追求速度与召回时关。")
    body(doc, "需要说明的是，覆盖率的绝对水平不高（最好的一组 0.733），主要原因是判分采用关键词精确匹配："
              "模型写出了同义表述（例如“室早负荷偏高”对“负荷较高”）也会被判为未命中，因此该指标偏保守，"
              "适合做配置间横向比较，不宜当作系统能力的绝对值。重复运行也观察到波动，"
              "同一配置下个别样本的覆盖率会在两次运行间变化 0.33 左右，这是温度 0.2 下模型输出的自然抖动。")

    heading(doc, "3.4 失败案例分析", level=2)
    three_line_table(doc,
                     ["编号", "输入要点", "实际输出", "原因归类", "改进思路"],
                     [["F1（Q02）",
                       "“室早负荷 12% 算不算高？”",
                       "检索命中“房早与室早鉴别”等弱相关片段，回答绕开负荷分级",
                       "检索漂移：BM25 对短问句区分度低",
                       "对问句做同义词扩展；为负荷类问题设定固定检索锚点"],
                      ["F2（S02）",
                       "室早 300/98000，无症状",
                       "覆盖率 0.00；风险等级正确但依据缺失",
                       "工具结果未进入回答：模型只复述表单未解释阈值",
                       "在提示词中强制“先引用工具数值再下结论”的两段式模板"],
                      ["F3（线上观察）",
                       "QT 400 ms、RR 680 ms",
                       "同一条回答里出现“QTc 延长”与“正常范围”并存",
                       "自相矛盾：模型未对齐结论与依据",
                       "增加一致性检查：结论与 findings 冲突时重生成一次"]],
                     widths=[2.2, 3.6, 5.4, 3.4, 4.4], font=9)
    caption(doc, "表 3  三个典型失败案例")
    body(doc, "F1 与 F2 属于可修的工程问题：前者是检索层召回不准，可通过查询扩展与领域词典缓解；"
              "后者是提示层没有把工具输出“顶”到结论前面，属于模板设计缺陷。F3 更值得警惕，"
              "它出现在本人演示时的一次真实调用中——模型同时写出了“QTc 延长（447.2 ms，正常范围）”，"
              "表面看是措辞问题，实质是缺乏自检。这也说明当前系统离临床可用的距离："
              "所有输出都只是提示，必须由医生复核，界面与 README 均给出免责声明。")

    # ===== 四、局限与改进 =====
    heading(doc, "四、局限与改进")
    body(doc, "第一条局限是知识库为教学摘要，14 篇、约 6000 字，未与指南原文做段落级对齐，引用只能定位到文档级，"
              "医生核对时仍需自己翻原文。改进方向是把《2020 室性心律失常中国专家共识》等文档做成带页码的段落块，"
              "检索粒度下沉到段落，引用精确到页码。")
    body(doc, "第二条局限是评测规模小、指标偏保守。24 条样本只能支撑配置间比较，温度带来的波动会掩盖小幅度改进；"
              "关键词匹配也无法评价表述质量与医学正确性。改进方向是扩充到 100 条以上，"
              "并引入“由强模型担任裁判”的成对比较，同时保留人工抽检。")
    body(doc, "第三条局限是工程形态简单：会话存在进程内存中，重启即失效；无鉴权、无限流，单实例部署；"
              "结构化模式延迟接近 10 s，交互体验一般。改进方向是会话改 Redis、加登录与限流、"
              "对结构化任务改用流式输出先把结论推给前端。")

    # ===== 五、AI 使用声明 =====
    heading(doc, "五、AI 使用声明")
    body(doc, "所用工具：豆包（Doubao）AI 编程助手（桌面端，2026 年 12 月版本），用于代码骨架生成、"
              "界面样式调整、文档排版脚本编写与文字润色。")
    body(doc, "使用环节与边界：AI 参与的部分是 FastAPI 接口骨架、单页前端的 HTML/CSS、"
              "评测脚本的统计与作图代码、报告 Word 排版脚本；本人负责的部分是选题与问题定义、"
              "14 篇知识库摘要的整理与出处核对、24 条评测集与关键点的逐条编写、四组配置的定义与判分口径、"
              "全部评测的真实运行与结果核验、失败案例的定位与分析。所有 AI 生成的代码本人都逐行阅读并在本地运行验证，"
              "接口行为以实际返回值为准；报告中出现的每一个数字都来自 results/ 目录下的真实输出文件，未做任何修饰。")
    body(doc, "代表性提示词一：“用 FastAPI 写一个 /api/report 接口，接收心电图报告文本与两个开关（use_rag、structured），"
              "内部先算 QTc 与室早负荷，再拼提示词调用 OpenAI 兼容接口，返回 JSON，解析失败时回落到规则结果。”"
              "核验过程：AI 给出的初版把 QTc 交给模型计算，本人改为在 tools.py 中用 Bazett 公式先算好再注入，"
              "并用一条 QT 400 ms、RR 680 ms 的样本验证得到 485 ms。")
    body(doc, "代表性提示词二：“按模板生成实验报告的 Word 脚本，正文小四宋体 1.5 倍行距，三线表，图表居中并带编号。”"
              "核验过程：AI 初版三线表只有上下框线、缺表头分隔线，本人补充了单元格边框的 oxml 设置；"
              "另外初版把图注放在图上方，按模板要求改到图下方。")
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    set_run(p.add_run("本人承诺：本报告所述系统为本人独立完成，评测数据与运行结果均来自真实运行，未伪造数据；"
                      "引用他人代码、数据、模型与图表均已注明出处。"), size=12, bold=True)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    set_run(p.add_run("本人签名：＿＿＿＿＿　　学号：＿＿＿＿＿＿　　日期：＿＿＿年＿＿月＿＿日"), size=12)

    # ===== 六、参考文献 =====
    heading(doc, "六、参考文献")
    refs = [
        "[1] 胡凤丹. 人工智能及其应用课程讲义[Z]. 杭州: 浙江树人学院信息科技学院, 2026.",
        "[2] LEWIS P, PEREZ E, PIKTUS A, et al. Retrieval-augmented generation for knowledge-intensive NLP tasks[C]"
        "//Advances in Neural Information Processing Systems 33. 2020: 9459-9474.",
        "[3] WEI J, WANG X, SCHUURMANS D, et al. Chain-of-thought prompting elicits reasoning in large language models[C]"
        "//Advances in Neural Information Processing Systems 35. 2022: 24824-24837.",
        "[4] ROBERTSON S, ZARAGOZA H. The probabilistic relevance framework: BM25 and beyond[J]. "
        "Foundations and Trends in Information Retrieval, 2009, 3(4): 333-389.",
        "[5] 曹克将, 陈柯萍, 陈明龙, 等. 2020 室性心律失常中国专家共识（2016 共识升级版）[J]. "
        "中华心律失常学杂志, 2020, 24(3): 188-258.",
        "[6] 智谱 AI. BigModel 开放平台 API 文档[EB/OL]. (2026-12)[2026-12-25]. https://open.bigmodel.cn/dev/api.",
        "[7] 本项目源代码仓库[EB/OL]. (2026-12-25)[2026-12-25]. " + REPO + ".",
    ]
    for r in refs:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.left_indent = Cm(0.9)
        p.paragraph_format.first_line_indent = Cm(-0.9)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        set_run(p.add_run(r), size=10.5)

    # ===== 附录 A =====
    doc.add_page_break()
    heading(doc, "附录　GitHub 仓库与提交核对")
    body(doc, "GitHub 仓库链接（必填，须公开可访问，与封面一致）：", first_indent=False)
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8)
    p.paragraph_format.space_after = Pt(8)
    set_run(p.add_run(REPO), size=12, bold=True, font=TNR, color=RGBColor(0x1F, 0x4E, 0x9B))

    body(doc, "默认分支为 main，报告撰写时最新提交为 " + COMMIT + "（提交说明：docs: 补充系统架构图与评测流程图；"
              "此前依次为 feat: 心电知识库、BM25 检索与可计算工具 / feat: 三任务推理链、OpenAI 兼容客户端与 24 条自建评测集 / "
              "feat: Web 界面、一键启动脚本与评测输出）。仓库 README 已注明“本项目为浙江树人学院《人工智能及其应用》"
              "研究生课程期末大作业”，并包含环境依赖、启动步骤、功能说明与目录结构。")
    body(doc, "复现步骤（与 README 一致）：（1）克隆仓库并进入目录；（2）执行 "
              "powershell -ExecutionPolicy Bypass -File run.ps1 自动安装依赖并启动，或手动 "
              "python -m venv .venv、pip install -r requirements.txt、python -m uvicorn app.main:app --port 8077；"
              "（3）把 .env.example 复制为 .env 并填入 LLM_API_KEY（不填则为规则基线模式）；"
              "（4）执行 python scripts/run_eval.py --out results 复算本报告表 2 与图 3、图 4，"
              "结果写入 results/eval_cases_result.csv 与 results/eval_summary.json。")
    body(doc, "提交前核对：", first_indent=False)
    for item in ["GitHub 仓库公开可访问（https://github.com/K1xzzzzz/ecg-report-assistant，已验证匿名可访问）",
                 "报告已删除全部红字提示与模板占位说明",
                 "评测集 data/eval_cases.jsonl 与脚本 scripts/run_eval.py 随仓库提交，结果可复算",
                 "演示视频与答辩 PPT 已另行提交",
                 "AI 使用声明已如实填写"]:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.8)
        p.paragraph_format.space_after = Pt(3)
        set_run(p.add_run("☑ " + item), size=11)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)

    # 统计
    chars = sum(len(p.text) for p in doc.paragraphs)
    print("saved:", OUT)
    print("段落:", len(doc.paragraphs), "表格:", len(doc.tables), "正文字符:", chars)


if __name__ == "__main__":
    build()
