import logging
import os
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel
from sqlalchemy import text

from .agent import (
    build_agent,
    build_llm,
    extract_final_text,
    extract_sql_from_messages,
)
from .db import build_schema_context, fetch_schema, list_tables, make_engine, FastSQLDatabase
from .few_shot import FewShotStore, format_few_shot
from .sql_tools import (
    apply_simple_rewrite,
    is_destructive_sql,
    looks_like_simple_followup,
    validate_sql,
)
from .utils import TTLCache, check_conversational

load_dotenv()


@dataclass
class Settings:
    ai_provider: str = os.getenv("AI_PROVIDER", "openai").strip().lower()
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    claude_api_key: str = os.getenv("CLAUDE_API_KEY", "").strip()
    claude_model: str = os.getenv("CLAUDE_MODEL", "claude-haiku-4-5-20251001").strip()
    db_path: str = os.getenv("DB_PATH", "data/chinook.sqlite").strip()
    cors_origins: str = os.getenv("CORS_ORIGINS", "http://localhost:3000").strip()
    cors_origin_regex: str = os.getenv("CORS_ORIGIN_REGEX", "").strip()


settings = Settings()
BASE_DIR = Path(__file__).resolve().parent.parent
FEEDBACK_DIR = BASE_DIR / "feedback"
FEEDBACK_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("chinook")

state: dict = {}
session_context = TTLCache(ttl_seconds=6 * 3600, maxsize=500)
query_session = TTLCache(ttl_seconds=24 * 3600, maxsize=2000)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_path = settings.db_path
    if not Path(db_path).is_absolute():
        db_path = (BASE_DIR / db_path).as_posix()
    if not Path(db_path).exists():
        raise RuntimeError(
            f"Database file not found: {db_path}. "
            f"Place chinook.sqlite at backend/data/chinook.sqlite."
        )

    engine = make_engine(db_path)
    tables = list_tables(engine)
    schema = fetch_schema(engine, tables)
    sql_db = FastSQLDatabase(engine=engine, schema_map=schema, include_tables=tables)
    schema_context = build_schema_context(tables, schema)

    llm = build_llm(settings.ai_provider, settings)
    agent = build_agent(llm, sql_db, schema_context)

    few_shot = FewShotStore(
        seed_path=BASE_DIR / "data" / "few_shot_seed.yaml",
        approved_path=FEEDBACK_DIR / "approved.json",
        rejected_path=FEEDBACK_DIR / "rejected.json",
    )

    state.update({
        "engine": engine,
        "tables": tables,
        "schema": schema,
        "sql_db": sql_db,
        "llm": llm,
        "agent": agent,
        "few_shot": few_shot,
    })

    log.info(
        "Ready | provider=%s | model=%s | tables=%d",
        settings.ai_provider,
        settings.claude_model if settings.ai_provider == "anthropic" else settings.openai_model,
        len(tables),
    )
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(title="Chinook NL-to-SQL Agent", version="0.1.0", lifespan=lifespan)

cors_kwargs = {
    "allow_credentials": True,
    "allow_methods": ["*"],
    "allow_headers": ["*"],
    "allow_origins": [o.strip() for o in settings.cors_origins.split(",") if o.strip()],
}
if settings.cors_origin_regex:
    cors_kwargs["allow_origin_regex"] = settings.cors_origin_regex

app.add_middleware(CORSMiddleware, **cors_kwargs)


class HistoryItem(BaseModel):
    message: str
    is_assistant: bool


class ChatRequest(BaseModel):
    query: str
    session_id: Optional[str] = None
    history: list[HistoryItem] = []


class ChatResponse(BaseModel):
    output: str
    sql: Optional[str] = None
    query_id: str
    route: str


class FeedbackRequest(BaseModel):
    query_id: str


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "provider": settings.ai_provider,
        "tables": len(state.get("tables", [])),
    }


@app.get("/api/schema")
def schema() -> dict:
    return {"tables": state["tables"], "schema": state["schema"]}


@app.post("/api/chat", response_model=ChatResponse)
def chat(body: ChatRequest) -> ChatResponse:
    is_conv, conv_response = check_conversational(body.query)
    if is_conv:
        return ChatResponse(
            output=conv_response,
            sql=None,
            query_id=uuid.uuid4().hex,
            route="conversational",
        )

    session_id = body.session_id or uuid.uuid4().hex

    fast = _try_fast_followup(session_id, body.query)
    if fast:
        query_id = uuid.uuid4().hex
        query_session.set(query_id, {"question": body.query, "sql": fast["sql"]})
        session_context.set(session_id, {"question": body.query, "sql": fast["sql"]})
        return ChatResponse(
            output=fast["output"],
            sql=fast["sql"],
            query_id=query_id,
            route="fast_path",
        )

    matches = state["few_shot"].retrieve(body.query, top_k=3)
    few_shot_text = format_few_shot(matches)

    prior = session_context.get(session_id)
    prior_block = ""
    if prior and prior.get("sql"):
        prior_block = (
            "\nRECENT QUERY CONTEXT (reuse if relevant):\n"
            f"Previous question: {prior['question']}\n"
            f"Previous SQL: {prior['sql']}\n"
        )

    user_message = f"{few_shot_text}{prior_block}USER QUESTION: {body.query}"

    history_msgs: list = []
    for h in body.history[-6:]:
        if h.is_assistant:
            history_msgs.append(AIMessage(content=h.message))
        else:
            history_msgs.append(HumanMessage(content=h.message))

    config = {
        "configurable": {"thread_id": session_id},
        "recursion_limit": 12,
    }

    try:
        result = state["agent"].invoke(
            {"messages": history_msgs + [HumanMessage(content=user_message)]},
            config=config,
        )
    except Exception as exc:
        log.exception("Agent invocation failed")
        raise HTTPException(status_code=500, detail=str(exc))

    messages = result.get("messages", [])
    output = extract_final_text(messages)
    sql = extract_sql_from_messages(messages)

    if sql and is_destructive_sql(sql):
        return ChatResponse(
            output="I can only retrieve data, not modify it.",
            sql=None,
            query_id=uuid.uuid4().hex,
            route="blocked",
        )

    query_id = uuid.uuid4().hex
    query_session.set(query_id, {"question": body.query, "sql": sql})
    if sql:
        session_context.set(session_id, {"question": body.query, "sql": sql})

    return ChatResponse(
        output=output,
        sql=sql or None,
        query_id=query_id,
        route="full_agent",
    )


@app.post("/api/feedback/approve")
def approve(body: FeedbackRequest) -> dict:
    session = query_session.get(body.query_id)
    if not session:
        raise HTTPException(status_code=404, detail="Query ID not found or expired.")
    if not session.get("sql"):
        raise HTTPException(status_code=400, detail="No SQL associated with this query.")
    state["few_shot"].add_approved(
        question=session["question"],
        sql=session["sql"],
        query_id=body.query_id,
    )
    log.info("Approved | %s", session["question"][:80])
    return {"status": "approved"}


@app.post("/api/feedback/reject")
def reject(body: FeedbackRequest) -> dict:
    session = query_session.get(body.query_id)
    if not session:
        raise HTTPException(status_code=404, detail="Query ID not found or expired.")
    state["few_shot"].add_rejected(
        question=session.get("question", ""),
        sql=session.get("sql", ""),
        query_id=body.query_id,
    )
    log.info("Rejected | %s", session.get("question", "")[:80])
    return {"status": "rejected"}


def _try_fast_followup(session_id: str, query: str) -> Optional[dict]:
    if not looks_like_simple_followup(query):
        return None
    prior = session_context.get(session_id)
    if not prior or not prior.get("sql"):
        return None

    rewritten = apply_simple_rewrite(prior["sql"], query)
    if not rewritten:
        return None

    ok, err = validate_sql(rewritten, state["tables"], state["schema"])
    if not ok:
        log.warning("Fast-path validation failed: %s", err)
        return None

    try:
        with state["engine"].connect() as conn:
            result = conn.execute(text(rewritten))
            if not result.returns_rows:
                return None
            columns = list(result.keys())
            rows = [dict(r) for r in result.mappings().all()]
    except Exception as exc:
        log.warning("Fast-path execution failed: %s", exc)
        return None

    return {"output": _rows_to_markdown(columns, rows), "sql": rewritten}


def _rows_to_markdown(columns: list[str], rows: list[dict]) -> str:
    n = len(rows)
    if n == 0:
        return "Retrieved 0 rows.\n\nNo matching records were found."
    if n == 1 and len(columns) == 1:
        v = rows[0].get(columns[0])
        return f"Retrieved 1 value.\n\n**{columns[0]}:** {v}"
    if len(columns) == 1:
        items = "\n".join(f"- {r.get(columns[0])}" for r in rows)
        word = "row" if n == 1 else "rows"
        return f"Retrieved {n} {word}.\n\n**{columns[0]}**\n\n{items}"

    header = "| " + " | ".join(columns) + " |"
    sep = "| " + " | ".join(["---"] * len(columns)) + " |"
    body = []
    for r in rows:
        cells = []
        for c in columns:
            v = r.get(c)
            if v is None:
                cells.append("—")
            else:
                cells.append(str(v).replace("|", r"\|").replace("\n", " "))
        body.append("| " + " | ".join(cells) + " |")
    word = "row" if n == 1 else "rows"
    return f"Retrieved {n} {word}.\n\n{header}\n{sep}\n" + "\n".join(body)
