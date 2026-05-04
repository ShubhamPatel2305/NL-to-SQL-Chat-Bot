# backend

FastAPI + LangGraph agent that answers natural-language questions over the Chinook SQLite database.

## Layout

```
backend/
├── app/
│   ├── main.py        FastAPI app, endpoints, fast follow-up path
│   ├── agent.py       LLM provider switch, system prompt, ReAct agent
│   ├── db.py          SQLite engine, schema introspection, FastSQLDatabase wrapper
│   ├── sql_tools.py   Destructive-SQL gate, sqlglot validator, deterministic rewrites
│   ├── few_shot.py    Lexical retrieval over seed YAML + approved JSON
│   └── utils.py       TTL cache, conversational quick-replies
├── data/
│   ├── chinook.sqlite       (you place this file)
│   └── few_shot_seed.yaml   curated Q->SQL examples
├── feedback/                created at runtime (approved.json, rejected.json)
├── .env.example
└── requirements.txt
```

## Setup

1. Place `chinook.sqlite` at `backend/data/chinook.sqlite` (see `data/README.md`).

2. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate              # macOS/Linux
   .venv\Scripts\activate                 # Windows PowerShell

   pip install -r requirements.txt
   ```

   With `uv` instead:

   ```bash
   uv venv
   source .venv/bin/activate
   uv pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and fill in your API key:

   ```bash
   cp .env.example .env
   ```

4. Run the server:

   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

   Visit http://localhost:8000/docs for the interactive API docs.

## Endpoints

- `GET  /api/health` — service status, table count
- `GET  /api/schema` — full schema snapshot
- `POST /api/chat` — main NL-to-SQL endpoint
- `POST /api/feedback/approve` — mark a query's SQL as a good reference
- `POST /api/feedback/reject` — mark a query's SQL as incorrect

### Chat request shape

```json
{
  "query": "top 5 selling artists",
  "session_id": "optional-uuid-for-followups",
  "history": [
    { "message": "...", "is_assistant": false },
    { "message": "...", "is_assistant": true }
  ]
}
```

### Chat response shape

```json
{
  "output": "Markdown response",
  "sql": "SELECT ...",
  "query_id": "hex",
  "route": "fast_path | full_agent | conversational | blocked"
}
```

## Switching provider

Set `AI_PROVIDER=anthropic` and provide `CLAUDE_API_KEY` in `.env`.
