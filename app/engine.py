"""统一推理入口：检索 → 提示词 → 模型 → 解析校验，失败时降级到规则基线。"""
from __future__ import annotations

import json
import re
import time
from collections import defaultdict

from . import prompts, tools
from .config import DISCLAIMER, LLM_MODEL, PRICE_IN, PRICE_OUT, llm_ready
from .kb import load_kb
from .llm import LLMError, chat

_SESSIONS: dict[str, list[dict]] = defaultdict(list)


def cost_estimate(p_tokens: int, c_tokens: int) -> float:
    return (p_tokens / 1000.0) * PRICE_IN + (c_tokens / 1000.0) * PRICE_OUT


def _extract_json(text: str) -> dict | None:
    t = text.strip()
    t = re.sub(r"^```(?:json)?|```$", "", t, flags=re.M).strip()
    try:
        obj = json.loads(t)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        pass
    start = t.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(t)):
            if t[i] == "{":
                depth += 1
            elif t[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(t[start:i + 1])
                        return obj if isinstance(obj, dict) else None
                    except json.JSONDecodeError:
                        break
        start = t.find("{", start + 1)
    return None


def _meta(kind: str, rag: bool, structured: bool, latency: float,
          p_tokens: int = 0, c_tokens: int = 0, degraded: str | None = None) -> dict:
    return {
        "engine": kind,
        "model": LLM_MODEL if kind == "llm" else "rule-baseline",
        "use_rag": rag,
        "structured": structured,
        "latency_ms": round(latency, 1),
        "prompt_tokens": p_tokens,
        "completion_tokens": c_tokens,
        "cost_yuan": round(cost_estimate(p_tokens, c_tokens), 6),
        "degraded": degraded,
    }


def analyze_report(text: str, use_rag: bool = True, structured: bool = True,
                   force_rule: bool = False) -> dict:
    t0 = time.perf_counter()
    hits = load_kb().search(text, 3) if use_rag else []
    if force_rule or not llm_ready():
        res = tools.rule_report(text)
        res["meta"] = _meta("rule", use_rag, structured, (time.perf_counter() - t0) * 1000,
                            degraded=None if force_rule else "未配置模型，已使用规则基线")
        res["disclaimer"] = DISCLAIMER
        return res
    try:
        out = chat(prompts.report_messages(text, hits, structured))
        parsed = _extract_json(out["text"]) if structured else None
        if structured and parsed is None:
            raise LLMError("输出不是合法 JSON")
        if structured:
            base = tools.extract_measurements(text)
            meas = {k: v for k, v in (parsed.get("measurements") or {}).items() if v not in (None, "", "—")}
            for k, v in base.items():
                if meas.get(k) is None:
                    meas[k] = v
            res = {
                "rhythm": parsed.get("rhythm"),
                "measurements": meas,
                "findings": parsed.get("findings", []) or [],
                "conclusion": parsed.get("conclusion", []) or [],
                "advice": parsed.get("advice", []) or [],
                "citations": parsed.get("citations", []) or [],
                "risk_note": parsed.get("risk_note", ""),
                "summary": "；".join([str(x) for x in (parsed.get("conclusion") or [])]) or out["text"][:200],
            }
        else:
            res = {"text": out["text"], "summary": out["text"], "citations": hits[:2]}
        res["meta"] = _meta("llm", use_rag, structured, out["latency_ms"],
                            out["prompt_tokens"], out["completion_tokens"])
        res["raw"] = out["text"]
        res["retrieved"] = hits
        res["disclaimer"] = DISCLAIMER
        return res
    except LLMError as exc:
        res = tools.rule_report(text)
        res["meta"] = _meta("rule", use_rag, structured, (time.perf_counter() - t0) * 1000,
                            degraded=f"模型调用失败，已降级：{exc}")
        res["disclaimer"] = DISCLAIMER
        return res


def answer_question(question: str, use_rag: bool = True, session_id: str | None = None,
                    force_rule: bool = False) -> dict:
    t0 = time.perf_counter()
    hits = load_kb().search(question, 3) if use_rag else []
    history = _SESSIONS[session_id] if session_id else None
    if force_rule or not llm_ready():
        res = tools.rule_qa(question, hits)
        res["meta"] = _meta("rule", use_rag, False, (time.perf_counter() - t0) * 1000,
                            degraded=None if force_rule else "未配置模型，已使用检索基线")
        res["retrieved"] = hits
        res["disclaimer"] = DISCLAIMER
        if session_id:
            _SESSIONS[session_id] += [{"role": "user", "content": question},
                                      {"role": "assistant", "content": res["answer"]}]
        return res
    try:
        out = chat(prompts.qa_messages(question, hits, history))
        cited = re.findall(r"kb\d{2}", out["text"])
        res = {
            "answer": out["text"],
            "citations": [{"id": d["id"], "title": d["title"], "source": d["source"]}
                          for d in hits if d["id"] in cited] or (hits[:1] if hits else []),
            "meta": _meta("llm", use_rag, False, out["latency_ms"],
                          out["prompt_tokens"], out["completion_tokens"]),
            "retrieved": hits,
            "disclaimer": DISCLAIMER,
        }
        if session_id:
            _SESSIONS[session_id] += [{"role": "user", "content": question},
                                      {"role": "assistant", "content": out["text"][:800]}]
            _SESSIONS[session_id] = _SESSIONS[session_id][-12:]
        return res
    except LLMError as exc:
        res = tools.rule_qa(question, hits)
        res["meta"] = _meta("rule", use_rag, False, (time.perf_counter() - t0) * 1000,
                            degraded=f"模型调用失败，已降级：{exc}")
        res["retrieved"] = hits
        res["disclaimer"] = DISCLAIMER
        return res


def assess_risk(case: dict, use_rag: bool = True, structured: bool = True,
                force_rule: bool = False) -> dict:
    t0 = time.perf_counter()
    computed = tools.risk_assess(case)
    query = f"室早负荷 {computed['pvc_burden_pct']} QTc {computed['qtc_ms']} {case.get('history', '')}"
    hits = load_kb().search(query, 3) if use_rag else []
    if force_rule or not llm_ready():
        res = tools.rule_risk(case)
        res["computed"] = computed
        res["meta"] = _meta("rule", use_rag, structured, (time.perf_counter() - t0) * 1000,
                            degraded=None if force_rule else "未配置模型，已使用规则基线")
        res["retrieved"] = hits
        res["disclaimer"] = DISCLAIMER
        return res
    try:
        out = chat(prompts.risk_messages(case, hits, structured, computed))
        parsed = _extract_json(out["text"]) if structured else None
        if structured and parsed is None:
            raise LLMError("输出不是合法 JSON")
        if structured:
            res = {
                "level": parsed.get("level"),
                "pvc_burden_pct": parsed.get("pvc_burden_pct", computed["pvc_burden_pct"]),
                "qtc_ms": parsed.get("qtc_ms", computed["qtc_ms"]),
                "reasons": parsed.get("reasons", []) or [],
                "actions": parsed.get("actions", []) or [],
                "citations": parsed.get("citations", []) or [],
                "text": "风险等级：" + str(parsed.get("level")) + "\n依据：" + "；".join(
                    str(x) for x in (parsed.get("reasons") or []))
                        + "\n建议：" + "；".join(str(x) for x in (parsed.get("actions") or [])),
            }
        else:
            res = {"text": out["text"], "level": None, "citations": hits[:2]}
        res["computed"] = computed
        res["meta"] = _meta("llm", use_rag, structured, out["latency_ms"],
                            out["prompt_tokens"], out["completion_tokens"])
        res["raw"] = out["text"]
        res["retrieved"] = hits
        res["disclaimer"] = DISCLAIMER
        return res
    except LLMError as exc:
        res = tools.rule_risk(case)
        res["computed"] = computed
        res["meta"] = _meta("rule", use_rag, structured, (time.perf_counter() - t0) * 1000,
                            degraded=f"模型调用失败，已降级：{exc}")
        res["retrieved"] = hits
        res["disclaimer"] = DISCLAIMER
        return res
