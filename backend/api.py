import logging
import sys
from pathlib import Path
from contextlib import asynccontextmanager

backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from src.graph_rag import verify_and_rewrite, load_knowledge_index
from src.history_db import init_db, save_analysis, list_analyses, delete_analysis


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
        load_knowledge_index()
    except Exception:
        logging.getLogger(__name__).exception("Nie udało się przygotować bazy wiedzy lub historii.")
    yield


app = FastAPI(
    title="Hybrid GraphRAG Disinformation & Toxicity Analysis API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
        "*",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Treść tweeta lub wypowiedzi do analizy",
    )


class StyleModel(BaseModel):
    sentiment: str
    toxicity_score: float
    is_toxic: bool


class SourceModel(BaseModel):
    title: str
    url: str
    source_type: str
    snippet: str
    distance: float


class FactCheckModel(BaseModel):
    verdict: str
    explanation: str
    censored_text: str
    neutralized_text: str
    subgraph_edges: list[list[str]]
    sources: list[SourceModel] = Field(default_factory=list)


class AnalyzeResponse(BaseModel):
    style: StyleModel
    fact_check: FactCheckModel
    original_text: str
    text: str | None = None
    sentiment: str | None = None
    toxicity_score: float | None = None
    is_toxic: bool | None = None
    verdict: str | None = None
    explanation: str | None = None
    censored_text: str | None = None
    neutralized_text: str | None = None
    subgraph_edges: list[list[str]] | None = None
    sources: list[SourceModel] | None = None
    history_id: int | None = None
    created_at: str | None = None


class HistoryEntryModel(BaseModel):
    id: int
    created_at: str
    original_text: str
    verdict: str
    toxicity_score: float
    is_toxic: bool
    response: AnalyzeResponse


@app.get("/health")
def health_check():
    from src.graph_rag import get_active_model_info

    info = get_active_model_info()
    return {
        "status": "ok",
        "model": info["model"],
        "classifier": info["classifier"],
    }


@app.get("/api/history", response_model=list[HistoryEntryModel])
def get_history(limit: int = Query(default=30, ge=1, le=200)):
    try:
        return list_analyses(limit=limit)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Błąd podczas odczytu historii analiz: {str(exc)}",
        )


@app.delete("/api/history/{analysis_id}")
def remove_history_item(analysis_id: int):
    try:
        deleted = delete_analysis(analysis_id)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Błąd podczas usuwania wpisu z historii: {str(exc)}",
        )
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Nie znaleziono analizy o ID {analysis_id}.")
    return {"deleted": True, "id": analysis_id}


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze_tweet(payload: AnalyzeRequest):
    try:
        from src.classifier import analyze_style

        style_res = analyze_style(payload.text)
        rag_res = verify_and_rewrite(payload.text)

        raw_edges = rag_res.get("subgraph_edges", [])
        subgraph_edges = [list(edge) for edge in raw_edges]
        sources = rag_res.get("sources", [])

        fact_check_data = {
            "verdict": rag_res["verdict"],
            "explanation": rag_res["explanation"],
            "censored_text": rag_res["censored_text"],
            "neutralized_text": rag_res["neutralized_text"],
            "subgraph_edges": subgraph_edges,
            "sources": sources,
        }

        style_data = {
            "sentiment": style_res["sentiment"],
            "toxicity_score": style_res["toxicity_score"],
            "is_toxic": style_res["is_toxic"],
        }

        response_payload = {
            "style": style_data,
            "fact_check": fact_check_data,
            "original_text": payload.text,
            "text": payload.text,
            "sentiment": style_res["sentiment"],
            "toxicity_score": style_res["toxicity_score"],
            "is_toxic": style_res["is_toxic"],
            "verdict": rag_res["verdict"],
            "explanation": rag_res["explanation"],
            "censored_text": rag_res["censored_text"],
            "neutralized_text": rag_res["neutralized_text"],
            "subgraph_edges": subgraph_edges,
            "sources": sources,
        }

        try:
            history_id, created_at = save_analysis(payload.text, response_payload)
            response_payload["history_id"] = history_id
            response_payload["created_at"] = created_at
        except Exception:
            pass

        return response_payload
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Błąd podczas przeprowadzania analizy: {str(exc)}",
        )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
