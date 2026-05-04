from typing import Any
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_community.tools.sql_database.tool import (
    InfoSQLDatabaseTool,
    QuerySQLDatabaseTool,
)
from langchain_core.messages import AIMessage
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import MemorySaver

from .sql_tools import is_destructive_sql


SYSTEM_PROMPT = """You are an AI assistant connected to the Chinook music store database (SQLite).

Your job is to answer the user's question by querying the database and returning a clear, well-formatted response.

QUERY RULES
- Generate SQLite-dialect SQL only.
- Generate SELECT statements only. Never UPDATE, INSERT, DELETE, DROP, ALTER, TRUNCATE, MERGE, REPLACE, or CREATE.
- Use only the tables and columns shown in the schema context.
- Use explicit JOIN ... ON syntax. Prefer readable joined names over raw IDs in your SELECT list.
- Use English-friendly aliases for output columns.
- Add LIMIT only when the user asks for a top N or a small sample.
- Use 'YYYY-MM-DD' for date literals.

TOOLS
- You already have the full schema in the system context. Do NOT call the schema tool unless you genuinely need details for a specific table.
- Reach the SQL query in as few steps as possible.

OUTPUT
- Respond as clean Markdown.
- Start with a one-line summary stating what was retrieved and the row count.
- Tabular results: a pipe table. Non-tabular: a bullet list.
- If a query fails, fix it silently and retry. Do not expose database errors, missing-column errors, or SQL syntax to the user.
- If you still cannot get results, say "No matching records were found." Nothing more.
- Do not mention internal steps, tools, or debugging.
"""


class SafeQueryTool(QuerySQLDatabaseTool):
    def _run(self, query: str, run_manager: Any = None):
        if is_destructive_sql(query):
            return "ERROR: Only read-only SELECT queries are allowed."
        return super()._run(query, run_manager=run_manager)


def build_llm(provider: str, settings) -> Any:
    if provider == "anthropic":
        if not settings.claude_api_key:
            raise RuntimeError("CLAUDE_API_KEY is required when AI_PROVIDER=anthropic.")
        return ChatAnthropic(
            model=settings.claude_model,
            temperature=0,
            anthropic_api_key=settings.claude_api_key,
        )
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is required when AI_PROVIDER=openai.")
    return ChatOpenAI(
        model=settings.openai_model,
        temperature=0,
        openai_api_key=settings.openai_api_key,
    )


def build_agent(llm: Any, sql_db: Any, schema_context: str):
    tools = [
        InfoSQLDatabaseTool(db=sql_db),
        SafeQueryTool(db=sql_db),
    ]
    prompt = SYSTEM_PROMPT + "\n\n=== DATABASE SCHEMA ===\n" + schema_context
    return create_react_agent(
        model=llm,
        tools=tools,
        prompt=prompt,
        checkpointer=MemorySaver(),
    )


def extract_sql_from_messages(messages: list) -> str:
    for msg in reversed(messages):
        if isinstance(msg, AIMessage) and getattr(msg, "tool_calls", None):
            for tc in msg.tool_calls:
                if tc.get("name") == "sql_db_query":
                    q = tc.get("args", {}).get("query", "")
                    if q and "SELECT" in q.upper():
                        return q.strip()
    return ""


def extract_final_text(messages: list) -> str:
    for msg in reversed(messages):
        if not isinstance(msg, AIMessage):
            continue
        if getattr(msg, "tool_calls", None):
            continue
        content = msg.content
        if isinstance(content, list):
            parts = [b.get("text", "") for b in content if isinstance(b, dict)]
            text_value = " ".join(p for p in parts if p).strip()
        else:
            text_value = str(content).strip() if content else ""
        if text_value:
            return text_value
    return "I was unable to generate a response. Please try rephrasing your question."
