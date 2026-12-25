"""全局配置：模型接入与运行参数，全部来自环境变量或 .env。"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

KB_PATH = ROOT / "kb" / "knowledge.json"
CASES_PATH = ROOT / "data" / "eval_cases.jsonl"
RESULTS_DIR = ROOT / "results"

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://open.bigmodel.cn/api/paas/v4").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "glm-4-flash")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "60"))
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.2"))

# 计价（元 / 千 token），仅用于成本估算，可按所接入模型修改
PRICE_IN = float(os.getenv("PRICE_IN", "0.0"))
PRICE_OUT = float(os.getenv("PRICE_OUT", "0.0"))

DISCLAIMER = ("本系统输出由模型自动生成，仅供医学教育与科研参考，不能替代执业医师的诊断与处方。")


def llm_ready() -> bool:
    return bool(LLM_API_KEY and LLM_BASE_URL and LLM_MODEL)
