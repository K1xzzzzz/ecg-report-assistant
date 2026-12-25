"""提示词模板：三任务 × (零样本 / RAG / RAG+结构化约束)。"""
from __future__ import annotations

import json

SYSTEM_BASE = (
    "你是一名心电生理方向的研究助理，负责把心电图报告与心电知识转写为条理清晰的中文说明。"
    "要求：只使用提供的事实与常识，不编造检查结果；涉及诊断与用药时给出就医建议而非处方；"
    "语气客观，避免绝对化表述；回答控制在 300 字以内。"
)

SYSTEM_STRICT = (
    "你是一名心电生理方向的研究助理。必须严格按用户给定的 JSON 结构输出，不得输出 JSON 以外的任何文字；"
    "不确定的内容填 null 或在列表中写“待结合临床判断”，不得编造；引用知识库时必须使用给定的文档编号。"
)

REPORT_SPEC = {
    "rhythm": "基础节律，字符串",
    "measurements": {"pr_ms": "整数或 null", "qrs_ms": "整数或 null", "qtc_ms": "整数或 null"},
    "findings": ["关键测量与形态发现，字符串列表"],
    "conclusion": ["结论，字符串列表"],
    "advice": ["建议，字符串列表"],
    "citations": [{"id": "知识库编号", "title": "文档标题"}],
    "risk_note": "一句话风险提示",
}

RISK_SPEC = {
    "level": "低危/中危/高危之一",
    "pvc_burden_pct": "数值或 null",
    "qtc_ms": "数值或 null",
    "reasons": ["判断依据，字符串列表"],
    "actions": ["复查或处理建议，字符串列表"],
    "citations": [{"id": "知识库编号", "title": "文档标题"}],
}


def _ctx(hits: list[dict]) -> str:
    if not hits:
        return ""
    parts = []
    for d in hits:
        parts.append(f"[{d['id']}] {d['title']}（来源：{d['source']}）\n{d['content']}")
    return "可参考的知识库片段：\n" + "\n\n".join(parts) + "\n\n"


def report_messages(text: str, hits: list[dict], structured: bool) -> list[dict]:
    system = SYSTEM_STRICT if structured else SYSTEM_BASE
    user = _ctx(hits) + f"心电图报告原文：\n{text}\n\n"
    if structured:
        user += ("请输出如下 JSON（字段含义见括号）：\n"
                 + json.dumps(REPORT_SPEC, ensure_ascii=False, indent=2)
                 + "\n\n若有知识库片段被使用，在 citations 中列出其编号与标题。")
    else:
        user += "请按“节律—测量—结论—建议”四段解读这份报告，并在末尾列出所用知识库编号（若有）。"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def qa_messages(question: str, hits: list[dict], history: list[dict] | None = None) -> list[dict]:
    msgs = [{"role": "system", "content": SYSTEM_BASE}]
    if history:
        msgs.extend(history[-6:])
    user = _ctx(hits) + f"问题：{question}\n\n"
    user += ("请先给出结论，再给依据；如使用了知识库片段，在末尾以“参考：kb编号”标注；"
             "若问题超出心电知识范围或涉及个体诊断，请明确说明并建议就医。")
    msgs.append({"role": "user", "content": user})
    return msgs


def risk_messages(case: dict, hits: list[dict], structured: bool, computed: dict) -> list[dict]:
    system = SYSTEM_STRICT if structured else SYSTEM_BASE
    user = (_ctx(hits)
            + "患者测量与病史：\n" + json.dumps(case, ensure_ascii=False, indent=2)
            + "\n\n由系统工具计算得到（可直接引用，不要重算）：\n"
            + json.dumps(computed, ensure_ascii=False, indent=2)
            + "\n\n")
    if structured:
        user += ("请判断风险等级并输出如下 JSON：\n"
                 + json.dumps(RISK_SPEC, ensure_ascii=False, indent=2))
    else:
        user += "请给出风险等级、判断依据与随访建议，控制在 250 字以内。"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
