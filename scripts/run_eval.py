"""评测脚本：在自建评测集上跑 4 组配置，输出逐样本结果、汇总指标与结果图。

用法：
    python scripts/run_eval.py --out results
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import engine  # noqa: E402
from app.config import CASES_PATH, llm_ready  # noqa: E402

CONFIGS = [
    {"name": "C0 规则基线", "use_rag": False, "structured": False, "force_rule": True},
    {"name": "C1 大模型零样本", "use_rag": False, "structured": False, "force_rule": False},
    {"name": "C2 大模型+RAG", "use_rag": True, "structured": False, "force_rule": False},
    {"name": "C3 RAG+结构化", "use_rag": True, "structured": True, "force_rule": False},
]


def load_cases() -> list[dict]:
    return [json.loads(line) for line in CASES_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]


def flatten(res: dict) -> str:
    parts = []
    for key in ("text", "summary", "answer", "rhythm", "risk_note"):
        v = res.get(key)
        if isinstance(v, str):
            parts.append(v)
    for key in ("findings", "conclusion", "advice", "reasons", "actions"):
        v = res.get(key)
        if isinstance(v, list):
            parts.extend(str(x) for x in v)
    if "level" in res and res["level"]:
        parts.append(str(res["level"]))
    if isinstance(res.get("measurements"), dict):
        parts.extend(str(v) for v in res["measurements"].values() if v is not None)
    for k in ("pvc_burden_pct", "qtc_ms"):
        if res.get(k) is not None:
            parts.append(str(res[k]))
    return "\n".join(parts)


def run_one(case: dict, cfg: dict) -> dict:
    if case["task"] == "report":
        res = engine.analyze_report(case["input"], use_rag=cfg["use_rag"],
                                    structured=cfg["structured"], force_rule=cfg["force_rule"])
    elif case["task"] == "qa":
        res = engine.answer_question(case["input"], use_rag=cfg["use_rag"], force_rule=cfg["force_rule"])
    else:
        res = engine.assess_risk(case["input"], use_rag=cfg["use_rag"],
                                 structured=cfg["structured"], force_rule=cfg["force_rule"])

    text = flatten(res)
    hit = [kw for kw in case["rubric"] if kw.lower() in text.lower()]
    coverage = len(hit) / len(case["rubric"])
    cites = [c.get("id") for c in (res.get("citations") or []) if isinstance(c, dict)]
    gold = case.get("gold_docs") or []
    cite_ok = None
    if gold:
        cite_ok = int(bool(set(cites) & set(gold)))
    schema_ok = 1
    if cfg["structured"] and not cfg["force_rule"]:
        # 结构化合法率按任务分别校验：风险分层看 level，报告解读看 conclusion，问答看 answer
        if case["task"] == "risk":
            schema_ok = int(bool(res.get("level")))
        elif case["task"] == "report":
            schema_ok = int(bool(res.get("conclusion")))
        else:
            schema_ok = int(bool(res.get("answer")))
    meta = res.get("meta", {})
    return {
        "id": case["id"], "task": case["task"], "category": case["category"],
        "config": cfg["name"], "coverage": round(coverage, 3),
        "hits": "|".join(hit), "miss": "|".join(k for k in case["rubric"] if k not in hit),
        "citation_hit": cite_ok, "schema_ok": schema_ok,
        "latency_ms": meta.get("latency_ms", 0), "prompt_tokens": meta.get("prompt_tokens", 0),
        "completion_tokens": meta.get("completion_tokens", 0),
        "cost_yuan": meta.get("cost_yuan", 0), "engine": meta.get("engine"),
        "degraded": meta.get("degraded") or "",
        "answer": text[:600].replace("\n", " "),
    }


def summarize(rows: list[dict]) -> list[dict]:
    out = []
    for cfg in CONFIGS:
        sub = [r for r in rows if r["config"] == cfg["name"]]
        if not sub:
            continue
        covered = [r["coverage"] for r in sub]
        qa = [r for r in sub if r["citation_hit"] is not None]
        out.append({
            "config": cfg["name"],
            "n": len(sub),
            "coverage_mean": round(st.mean(covered), 3),
            "coverage_median": round(st.median(covered), 3),
            "task_success_rate": round(sum(1 for r in sub if r["coverage"] >= 0.75) / len(sub), 3),
            "citation_hit_rate": round(sum(r["citation_hit"] for r in qa) / len(qa), 3) if qa else None,
            "schema_valid_rate": round(sum(r["schema_ok"] for r in sub) / len(sub), 3),
            "latency_mean_ms": round(st.mean([r["latency_ms"] for r in sub]), 1),
            "latency_p90_ms": round(sorted(r["latency_ms"] for r in sub)[int(len(sub) * 0.9) - 1], 1),
            "tokens_total": sum(r["prompt_tokens"] + r["completion_tokens"] for r in sub),
            "cost_yuan": round(sum(r["cost_yuan"] for r in sub), 6),
            "degraded": sum(1 for r in sub if r["degraded"]),
        })
    return out


def plot(summary: list[dict], out_dir: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
    plt.rcParams["axes.unicode_minus"] = False

    names = [s["config"] for s in summary]
    x = range(len(names))
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    ax.bar([i - 0.22 for i in x], [s["coverage_mean"] for s in summary], 0.22, label="关键点覆盖率")
    ax.bar(list(x), [s["task_success_rate"] for s in summary], 0.22, label="任务成功率")
    ax.bar([i + 0.22 for i in x], [s["citation_hit_rate"] or 0 for s in summary], 0.22, label="引用命中率")
    ax.set_xticks(list(x))
    ax.set_xticklabels(names, fontsize=8.5)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("指标值")
    ax.legend(fontsize=8, frameon=False)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(out_dir / "fig_eval_quality.png", dpi=220)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    ax.bar(names, [s["latency_mean_ms"] for s in summary], color="#4b7bd1")
    ax.set_ylabel("平均响应时间 / ms")
    ax.tick_params(axis="x", labelsize=8.5)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(out_dir / "fig_eval_latency.png", dpi=220)
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--configs", default="all")
    ap.add_argument("--merge", action="store_true", help="与已有 CSV 合并，只覆盖本次重跑的配置")
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    cases = load_cases()
    print(f"评测样本 {len(cases)} 条；模型可用：{llm_ready()}")

    rerun = [cfg["name"] for cfg in CONFIGS
             if args.configs == "all" or cfg["name"][:2] in args.configs.split(",")]
    rows: list[dict] = []
    if args.merge and (out_dir / "eval_cases_result.csv").exists():
        import csv as _csv

        with open(out_dir / "eval_cases_result.csv", encoding="utf-8-sig") as f:
            old = list(_csv.DictReader(f))
        rows = [r for r in old if r["config"] not in rerun]
        for r in rows:
            for k in ("coverage", "citation_hit", "schema_ok", "latency_ms",
                      "prompt_tokens", "completion_tokens", "cost_yuan"):
                r[k] = float(r[k]) if "." in str(r[k]) else int(r[k] or 0)
        print(f"保留已有结果 {len(rows)} 行，本次重跑 {rerun}")
    for cfg in CONFIGS:
        if args.configs != "all" and cfg["name"][:2] not in args.configs.split(","):
            continue
        if not cfg["force_rule"] and not llm_ready():
            print(f"跳过 {cfg['name']}：未配置模型")
            continue
        for c in cases:
            rows.append(run_one(c, cfg))
            print(f"  [{cfg['name']}] {c['id']} coverage={rows[-1]['coverage']:.2f} "
                  f"{rows[-1]['latency_ms']}ms", flush=True)

    if not rows:
        print("没有可用的评测结果（未配置模型时只能跑 C0）")
        return 1

    import csv

    with open(out_dir / "eval_cases_result.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary = summarize(rows)
    (out_dir / "eval_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    plot(summary, out_dir)

    print("\n汇总：")
    for s in summary:
        print(f"  {s['config']}: 覆盖率 {s['coverage_mean']} 成功率 {s['task_success_rate']} "
              f"引用命中 {s['citation_hit_rate']} 延迟 {s['latency_mean_ms']}ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
