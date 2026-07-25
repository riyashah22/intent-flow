import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import get_settings
from .graph import build_graph
from .store import RunStore

settings = get_settings()
store = RunStore(settings.database_path)
graph = build_graph(settings)
web_dir = Path(__file__).parent / "web"


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    if settings.langfuse_public_key and settings.langfuse_secret_key:
        from langfuse import get_client
        get_client().flush()


app = FastAPI(title="IntentFlow", version="1.0.0", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=web_dir), name="assets")


class QueryRequest(BaseModel):
    query: str = Field(min_length=2, max_length=20_000)
    user_id: str = Field(default="demo-user", max_length=100)


@app.get("/")
async def index():
    return FileResponse(web_dir / "index.html")


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "llm": "groq" if settings.groq_api_key else "deterministic-fallback",
        "langfuse": "connected" if settings.langfuse_public_key else "not-configured",
    }


@app.get("/api/runs")
async def list_runs():
    return {"items": store.list()}


@app.post("/api/query")
async def run_query(payload: QueryRequest, request: Request):
    callbacks = []
    if settings.langfuse_public_key and settings.langfuse_secret_key:
        os.environ["LANGFUSE_HOST"] = settings.langfuse_base_url
        from langfuse.langchain import CallbackHandler
        callbacks.append(CallbackHandler())
    try:
        state = await graph.ainvoke(
            {"query": payload.query, "steps": []},
            config={
                "callbacks": callbacks,
                "run_name": "multi-agent-request",
                "metadata": {
                    "langfuse_user_id": payload.user_id,
                    "langfuse_session_id": request.headers.get("x-session-id", "web-demo"),
                    "langfuse_tags": ["langgraph", "multi-agent"],
                },
            },
        )
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Agent execution failed: {error}") from error
    return store.save(dict(state))
