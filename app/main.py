"""Web 服务入口：静态页面 + 三个核心功能的 JSON 接口。"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine
from .config import DISCLAIMER, LLM_MODEL, llm_ready
from .kb import load_kb

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"

app = FastAPI(title="心电报告解读与风险分层助手", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


class ReportReq(BaseModel):
    text: str = Field(min_length=5, description="心电图报告原文")
    use_rag: bool = True
    structured: bool = True


class QAReq(BaseModel):
    question: str = Field(min_length=2)
    session_id: str | None = None
    use_rag: bool = True


class RiskReq(BaseModel):
    case: dict
    use_rag: bool = True
    structured: bool = True


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health() -> dict:
    kb = load_kb()
    return {"status": "ok", "llm_ready": llm_ready(), "model": LLM_MODEL,
            "kb_docs": len(kb.docs), "disclaimer": DISCLAIMER}


@app.get("/api/kb")
def kb_search(q: str = "", top_k: int = 3) -> dict:
    if not q.strip():
        return {"query": q, "hits": []}
    return {"query": q, "hits": load_kb().search(q, top_k)}


@app.post("/api/report")
def api_report(req: ReportReq) -> dict:
    if not req.text.strip():
        raise HTTPException(400, "报告原文为空")
    return engine.analyze_report(req.text, use_rag=req.use_rag, structured=req.structured)


@app.post("/api/qa")
def api_qa(req: QAReq) -> dict:
    return engine.answer_question(req.question, use_rag=req.use_rag,
                                 session_id=req.session_id)


@app.post("/api/risk")
def api_risk(req: RiskReq) -> dict:
    if not req.case:
        raise HTTPException(400, "缺少测量数据")
    return engine.assess_risk(req.case, use_rag=req.use_rag, structured=req.structured)


@app.post("/api/session/reset")
def reset_session(session_id: str) -> dict:
    engine._SESSIONS.pop(session_id, None)
    return {"status": "reset", "session_id": session_id}
