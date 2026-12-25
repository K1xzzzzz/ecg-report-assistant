"""可计算工具与规则基线：QTc 计算、室早负荷、危险分层，以及无大模型时的兜底实现。"""
from __future__ import annotations

import math
import re

# ---------------------------------------------------------------- 可计算工具
def qtc_bazett(qt_ms: float, rr_ms: float) -> float:
    if rr_ms <= 0:
        raise ValueError("RR 间期必须为正")
    return qt_ms / math.sqrt(rr_ms / 1000.0)


def pvc_burden(pvc: int, total_beats: int) -> float:
    if total_beats <= 0:
        raise ValueError("总心搏数必须为正")
    return pvc / total_beats * 100.0


def qtc_flag(qtc: float, sex: str = "unknown") -> str:
    limit = 460.0 if sex == "female" else 450.0
    if qtc > 500:
        return "显著延长"
    if qtc > limit:
        return "延长"
    return "正常范围"


# ---------------------------------------------------------------- 危险分层
def risk_assess(case: dict) -> dict:
    hr = float(case.get("hr", 0) or 0)
    qt = float(case.get("qt_ms", 0) or 0)
    rr = float(case.get("rr_ms", 0) or (60000.0 / hr if hr else 0))
    pvc = int(case.get("pvc", 0) or 0)
    total = int(case.get("total_beats", 0) or 0)
    symptom = str(case.get("symptom", "") or "")
    history = str(case.get("history", "") or "")

    qtc = qtc_bazett(qt, rr) if qt and rr else float("nan")
    burden = pvc_burden(pvc, total) if total else float("nan")

    high_reasons: list[str] = []
    mid_reasons: list[str] = []
    actions: list[str] = []

    if any(k in symptom for k in ("晕厥", "黑矇", "抽搐")):
        high_reasons.append(f"存在报警症状：{symptom}")
        actions.append("尽快心内科就诊，评估是否为室性心律失常所致")
    if any(k in history for k in ("心肌梗死", "心衰", "心力衰竭", "心肌病")):
        high_reasons.append(f"合并器质性心脏病：{history}")
        actions.append("按器质性心脏病合并室早处理，完善超声心动图与动态心电图")
    if "家族" in history or "猝死" in history:
        high_reasons.append("猝死家族史")
        actions.append("评估遗传性心律失常可能，必要时电生理检查与基因检测")
    if not math.isnan(qtc) and qtc > 500:
        high_reasons.append(f"QTc 显著延长（{qtc:.0f} ms）")
        actions.append("排查低钾低镁与致 QT 延长药物，避免使用延长 QT 的药物")
    elif not math.isnan(qtc) and qtc > 450:
        mid_reasons.append(f"QTc 处于延长区间（{qtc:.0f} ms）")
        actions.append("复查电解质并复核 QT 测量，必要时行动态心电图")

    if not math.isnan(burden):
        if burden >= 10:
            mid_reasons.append(f"室早负荷偏高（{burden:.1f}%）")
            actions.append("建议超声心动图评估左室功能，并与心内科讨论消融适应证")
        elif burden >= 1:
            mid_reasons.append(f"室早负荷中等（{burden:.1f}%）")
            actions.append("3～6 个月复查动态心电图，观察负荷变化")
        elif pvc == 0:
            actions.append("未见室早，按常规体检结论处理")
        else:
            mid_reasons.append(f"室早负荷低（{burden:.2f}%）")

    if not mid_reasons and not high_reasons:
        actions.append("去除诱因（咖啡因、熬夜、情绪），保持随访")
        actions.append("如出现心悸加重、黑矇或晕厥，及时就诊")

    level = "高危" if high_reasons else ("中危" if mid_reasons else "低危")
    if level != "低危":
        actions.append("以上为风险提示，最终判断需结合临床与影像学资料")

    return {
        "level": level,
        "qtc_ms": None if math.isnan(qtc) else round(qtc, 1),
        "qtc_flag": None if math.isnan(qtc) else qtc_flag(qtc, str(case.get("sex", "unknown"))),
        "pvc_burden_pct": None if math.isnan(burden) else round(burden, 2),
        "high_reasons": high_reasons,
        "mid_reasons": mid_reasons,
        "actions": actions,
    }


# ---------------------------------------------------------------- 规则基线（无大模型时的兜底）
def rule_report(text: str) -> dict:
    """基于关键词与阈值的心电图报告解读，作为 C0 规则基线与降级方案。"""
    findings: list[str] = []
    concl: list[str] = []
    advice: list[str] = []

    m_pr = re.search(r"PR[^0-9]{0,6}(\d{2,3})\s*ms", text, re.I)
    m_qrs = re.search(r"QRS[^0-9]{0,10}(\d{2,3})\s*ms", text, re.I)
    m_qt = re.search(r"QT[^c][^0-9]{0,6}(\d{2,3})\s*ms", text, re.I)
    m_rr = re.search(r"RR[^0-9]{0,6}(\d{3,4})\s*ms", text, re.I)
    m_hr = re.search(r"心率[^0-9]{0,6}(\d{2,3})", text)

    if "窦性心律" in text:
        findings.append("基础节律为窦性心律")
    if "房颤" in text or ("f 波" in text and "不齐" in text):
        concl.append("心房颤动")
        advice.append("评估 CHA2DS2-VASc 评分并决定是否抗凝")
    if "宽大畸形" in text or "室性早搏" in text or "室早" in text:
        concl.append("室性早搏")
        if "代偿间歇完全" in text:
            findings.append("室早伴完全代偿间歇，支持室性起源")
        advice.append("计算 24 小时室早负荷，评估是否需要进一步检查")
    if "起搏" in text:
        concl.append("起搏心律")
    if "文氏" in text or ("PR" in text and "逐渐延长" in text):
        concl.append("二度 I 型房室传导阻滞（文氏现象）")
    if m_pr and int(m_pr.group(1)) > 200:
        concl.append(f"一度房室传导阻滞（PR {m_pr.group(1)} ms）")
    if m_qrs and int(m_qrs.group(1)) >= 120:
        findings.append(f"QRS 增宽（{m_qrs.group(1)} ms）")
    if m_qt and m_rr:
        q = qtc_bazett(float(m_qt.group(1)), float(m_rr.group(1)))
        findings.append(f"QTc（Bazett）约 {q:.0f} ms")
        if q > 460:
            concl.append(f"QTc 延长（{q:.0f} ms）")
            advice.append("复查电解质，复核致 QT 延长药物")
    if m_hr:
        hr = int(m_hr.group(1))
        if hr < 60:
            findings.append(f"心率偏慢（{hr} 次/分）")
        elif hr > 100:
            findings.append(f"心率偏快（{hr} 次/分）")
        else:
            findings.append(f"心率 {hr} 次/分，属正常范围")
    if not concl:
        concl.append("未见明确异常结论，属正常范围")
    if not advice:
        advice.append("保持规律作息，常规随访")

    summary = "；".join(findings) if findings else "报告描述较少，无法提取足够信息"
    return {
        "rhythm": "窦性心律" if "窦性" in text else "需结合原图判断",
        "measurements": extract_measurements(text),
        "findings": findings,
        "conclusion": concl,
        "advice": advice,
        "summary": summary,
        "citations": [],
    }


def extract_measurements(text: str) -> dict:
    """从报告文本抽取常用测量值，并补算 QTc（Bazett），供界面统一展示。"""
    def grab(pattern: str) -> float | None:
        m = re.search(pattern, text, re.I)
        return float(m.group(1)) if m else None

    pr = grab(r"PR[^0-9]{0,6}(\d{2,3})\s*ms")
    qrs = grab(r"QRS[^0-9]{0,10}(\d{2,3})\s*ms")
    qt = grab(r"QT[^c][^0-9]{0,6}(\d{2,3})\s*ms")
    rr = grab(r"RR[^0-9]{0,6}(\d{3,4})\s*ms")
    hr = grab(r"心率[^0-9]{0,6}(\d{2,3})")
    qtc = qtc_bazett(qt, rr) if (qt and rr) else None
    return {
        "pr_ms": None if pr is None else int(pr),
        "qrs_ms": None if qrs is None else int(qrs),
        "qt_ms": None if qt is None else int(qt),
        "rr_ms": None if rr is None else int(rr),
        "hr_bpm": None if hr is None else int(hr),
        "qtc_ms": None if qtc is None else round(qtc, 1),
    }


def rule_qa(query: str, hits: list[dict]) -> dict:
    """检索式抽取基线：直接给出最相关知识库片段，不做生成。"""
    if not hits:
        return {"answer": "知识库中没有检索到相关内容，建议咨询心内科医师。",
                "citations": [], "confidence": "low"}
    top = hits[0]
    answer = f"根据《{top['title']}》：{top['content']}"
    return {"answer": answer,
            "citations": [{"id": d["id"], "title": d["title"], "source": d["source"]} for d in hits[:2]],
            "confidence": "medium" if top["score"] > 3 else "low"}


def rule_risk(case: dict) -> dict:
    r = risk_assess(case)
    lines = [f"风险等级：{r['level']}"]
    if r["pvc_burden_pct"] is not None:
        lines.append(f"室早负荷：{r['pvc_burden_pct']}%")
    if r["qtc_ms"] is not None:
        lines.append(f"QTc：{r['qtc_ms']} ms（{r['qtc_flag']}）")
    for x in r["high_reasons"] + r["mid_reasons"]:
        lines.append(f"依据：{x}")
    lines.append("建议：" + "；".join(r["actions"]))
    return {"text": "\n".join(lines), **r, "citations": []}
