# -*- coding: utf-8 -*-
"""从 results/eval_cases_result.csv 重新汇总指标并重绘结果图（不重复调用模型）。"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_eval import plot, summarize  # noqa: E402

CSV = ROOT / "results" / "eval_cases_result.csv"
OUT = ROOT / "results"


def parse(row: dict) -> dict:
    def num(key, cast):
        v = str(row.get(key, "")).strip()
        if v in ("", "None", "nan"):
            return 0
        return cast(float(v))

    cite = str(row.get("citation_hit", "")).strip()
    # 引用命中率只在知识问答样本上统计，其余任务的 0/空 一律视为不适用
    cite_val = None
    if row["task"] == "qa" and cite not in ("", "None"):
        cite_val = int(float(cite))
    return {
        "id": row["id"],
        "task": row["task"],
        "category": row["category"],
        "config": row["config"],
        "coverage": float(row["coverage"]),
        "hits": row.get("hits", ""),
        "miss": row.get("miss", ""),
        "citation_hit": cite_val,
        "schema_ok": num("schema_ok", int),
        "latency_ms": num("latency_ms", float),
        "prompt_tokens": num("prompt_tokens", int),
        "completion_tokens": num("completion_tokens", int),
        "cost_yuan": num("cost_yuan", float),
        "engine": row.get("engine", ""),
        "degraded": row.get("degraded", ""),
        "answer": row.get("answer", ""),
    }


def main() -> int:
    with open(CSV, encoding="utf-8-sig") as f:
        rows = [parse(r) for r in csv.DictReader(f)]
    summary = summarize(rows)
    (OUT / "eval_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    plot(summary, OUT)
    for s in summary:
        print(f"{s['config']}: 覆盖率 {s['coverage_mean']} 成功率 {s['task_success_rate']} "
              f"引用 {s['citation_hit_rate']} 结构化 {s['schema_valid_rate']} "
              f"延迟 {s['latency_mean_ms']}/{s['latency_p90_ms']} token {s['tokens_total']} 降级 {s['degraded']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
