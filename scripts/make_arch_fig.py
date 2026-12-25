# -*- coding: utf-8 -*-
"""绘制系统架构图与评测流程图（供报告与 PPT 使用）。"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)

C_FRONT = "#DCE9F7"
C_API = "#E4F0DE"
C_CORE = "#FBE7D6"
C_DATA = "#EDE4F5"
EDGE = "#5B6B7B"


def box(ax, x, y, w, h, text, color, fs=9, bold=False):
    patch = FancyBboxPatch(
        (x - w / 2, y - h / 2),
        w,
        h,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=1.2,
        edgecolor=EDGE,
        facecolor=color,
    )
    ax.add_patch(patch)
    ax.text(
        x,
        y,
        text,
        ha="center",
        va="center",
        fontsize=fs,
        fontweight="bold" if bold else "normal",
        linespacing=1.5,
    )


def arrow(ax, p1, p2, text="", style="-|>", ls="-"):
    ax.annotate(
        "",
        xy=p2,
        xytext=p1,
        arrowprops=dict(arrowstyle=style, color=EDGE, linewidth=1.2, linestyle=ls),
    )
    if text:
        ax.text(
            (p1[0] + p2[0]) / 2,
            (p1[1] + p2[1]) / 2 + 0.12,
            text,
            ha="center",
            va="bottom",
            fontsize=8,
            color="#33414F",
        )


def draw_arch():
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(11.5, 6.6), dpi=200)
    ax.set_xlim(0, 11.5)
    ax.set_ylim(0, 6.6)
    ax.axis("off")

    # 层标签
    for y, label in [
        (5.85, "表现层"),
        (4.55, "服务层"),
        (2.95, "核心引擎"),
        (1.15, "数据与评测"),
    ]:
        ax.text(0.15, y, label, fontsize=9, color="#7A8794", rotation=90, va="center")

    # 表现层：四个模块
    mods = [
        (2.05, "① 报告解读\n粘贴报告/测量值"),
        (4.55, "② 知识问答\n多轮追问"),
        (7.05, "③ 风险分层\n表单输入"),
        (9.55, "④ 知识库检索\nBM25 命中解释"),
    ]
    for x, t in mods:
        box(ax, x, 5.55, 2.15, 0.95, t, C_FRONT, fs=9)
    ax.text(5.75, 6.35, "浏览器单页前端（原生 HTML/CSS/JS，无构建步骤）", ha="center", fontsize=9.5, color="#33414F")

    # 服务层
    box(ax, 5.75, 4.55, 9.4, 0.85, "FastAPI：/api/report  /api/qa  /api/triage  /api/kb/search  /api/health  +  会话记忆（最近 6 轮）", C_API, fs=9)
    for x, _ in mods:
        arrow(ax, (x, 5.07), (x, 4.98))

    # 核心引擎流水
    steps = [
        (1.35, "检索\n字符级 BM25\nTop-k 片段"),
        (3.35, "工具计算\nQTc / 室早负荷\n危险分层阈值"),
        (5.35, "提示构造\nJSON schema\n+ 引用约束"),
        (7.35, "模型调用\nOpenAI 兼容\n流式/非流式"),
        (9.35, "校验与降级\nJSON 解析\n失败转规则"),
    ]
    for x, t in steps:
        box(ax, x, 2.95, 1.85, 1.15, t, C_CORE, fs=8.5)
        arrow(ax, (x - 0.92, 4.12), (x - 0.92, 3.53), ls=":" if x < 9 else "-")
    for i in range(len(steps) - 1):
        arrow(ax, (steps[i][0] + 0.93, 2.95), (steps[i + 1][0] - 0.93, 2.95))

    ax.text(5.75, 2.05, "engine.py：一次请求的完整链路（工具先算数，模型只负责表述，引用必须落到 kb 编号）", ha="center", fontsize=9, color="#33414F")

    # 数据层
    box(ax, 2.35, 1.15, 4.0, 1.05, "kb/knowledge.json\n14 篇心电知识摘要（含出处）", C_DATA, fs=9)
    box(ax, 7.05, 1.15, 4.4, 1.05, "data/eval_cases.jsonl  24 条\n脚本 scripts/run_eval.py → results/", C_DATA, fs=9)
    arrow(ax, (2.35, 1.7), (1.35, 2.36), ls=":")
    arrow(ax, (7.05, 1.7), (9.35, 2.36), ls=":")

    fig.savefig(OUT / "fig_arch.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def draw_eval_flow():
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(11.0, 3.4), dpi=200)
    ax.set_xlim(0, 11.0)
    ax.set_ylim(0, 3.4)
    ax.axis("off")

    labels = [
        (1.0, "24 条评测集\n每类含正常/边界/失败"),
        (3.0, "四组配置\nC0 规则 / C1 零样本"),
        (5.0, "调用与计时\n记录 token 与延迟"),
        (7.0, "自动判分\n关键点覆盖 + 引用命中\n+ JSON 合法率"),
        (9.4, "汇总与作图\neval_summary.json\nfig_eval_*.png"),
    ]
    colors = [C_DATA, C_FRONT, C_API, C_CORE, C_DATA]
    for (x, t), c in zip(labels, colors):
        box(ax, x, 1.75, 1.85, 1.2, t, c, fs=8.5)
    for i in range(len(labels) - 1):
        arrow(ax, (labels[i][0] + 0.93, 1.75), (labels[i + 1][0] - 0.93, 1.75))
    ax.text(5.5, 2.85, "评测流程（同一份题目、同一套判分函数，只替换配置）", ha="center", fontsize=10, color="#33414F")

    fig.savefig(OUT / "fig_eval_flow.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    draw_arch()
    draw_eval_flow()
    print("saved", OUT / "fig_arch.png", OUT / "fig_eval_flow.png")
