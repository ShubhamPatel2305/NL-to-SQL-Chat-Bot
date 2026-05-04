# langgraph-nl2sql-chinook

Natural-language SQL agent over the Chinook music store SQLite database. Built with FastAPI + LangGraph on the backend and Next.js on the frontend. Demonstrates schema-grounded SQL generation, conversational follow-ups, a destructive-SQL gate, sqlglot-based validation, few-shot retrieval over an approved-examples store, and a provider switch between OpenAI and Anthropic.

## Layout

```
.
├── backend/      FastAPI + LangGraph agent
└── frontend/     Next.js 14 chat UI
```

Each folder has its own README with detailed setup. The short version:

## Quick start

### 1. Get the database

Download `Chinook_Sqlite.sqlite` from https://github.com/lerocha/chinook-database/releases, rename it to `chinook.sqlite`, and drop it at `backend/data/chinook.sqlite`.

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate         # macOS/Linux
# .venv\Scripts\activate          # Windows PowerShell
pip install -r requirements.txt
cp .env.example .env
# open .env and paste your OPENAI_API_KEY
uvicorn app.main:app --reload --port 8000
```

API docs at http://localhost:8000/docs.

### 3. Frontend

In a second terminal:

```bash
cd frontend
npm install
cp .env.example .env.local
# open .env.local and replace Your Name / your-handle
npm run dev
```

Open http://localhost:3000.

## What the agent does

- Schema introspection happens once at startup; the agent prompt always carries the full schema.
- Every user question first hits a conversational guard for greetings/thanks/etc.
- Short follow-up phrases like `for 2011` or `sort descending` are handled by a deterministic fast path: rewrite the previous SQL, validate it with sqlglot against the live schema, execute it, format rows as Markdown. No LLM call.
- Anything else goes to the full LangGraph ReAct agent with two tools: `sql_db_schema` (rarely needed since schema is in-context) and a SafeQueryTool that blocks destructive SQL before execution.
- Few-shot retrieval: top-3 lexically similar past Q→SQL pairs are pulled from `data/few_shot_seed.yaml` (and any `feedback/approved.json` entries), and prepended to the user message.
- Approve / reject buttons on each agent response feed the few-shot store. Approved entries become reference examples for future queries.

## Provider switch

Default is OpenAI `gpt-4o-mini`. To use Anthropic, set in `backend/.env`:

```
AI_PROVIDER=anthropic
CLAUDE_API_KEY=sk-ant-...
```

Restart the backend.

## Endpoints

- `GET  /api/health`
- `GET  /api/schema`
- `POST /api/chat`
- `POST /api/feedback/approve`
- `POST /api/feedback/reject`
