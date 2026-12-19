"""AgroOrbit API. Run: uvicorn app.main:app --reload   Docs: http://127.0.0.1:8000/docs"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import ai, core
from app.config import get_settings
from app.db.seed import init_db
from app.storage import get_storage
from app.db.session import SessionLocal


def enable_langsmith() -> None:
    s = get_settings()
    if s.langsmith_api_key:  # LangGraph and LangChain read these and trace every node
        os.environ.setdefault("LANGSMITH_TRACING", "true")
        os.environ.setdefault("LANGSMITH_API_KEY", s.langsmith_api_key)
        os.environ.setdefault("LANGSMITH_PROJECT", s.langsmith_project)


@asynccontextmanager
async def lifespan(_: FastAPI):
    enable_langsmith()
    get_storage()  # fail at start, not on the first upload, when storage settings are incomplete
    init_db()
    from app.agent.retriever import store_chunks
    with SessionLocal() as db:
        store_chunks(db)
    yield


app = FastAPI(title="AgroOrbit API", version="0.1.0", lifespan=lifespan,
              description="Rules score. AI explains. RL proposes, rules decide. Sample scores and simulated results are labelled.")
app.add_middleware(CORSMiddleware, allow_origins=get_settings().origins, allow_origin_regex=r"https://[a-z0-9-]+\.(vercel\.app|onrender\.com)",
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(core.router)
app.include_router(ai.router)
