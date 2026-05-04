import sqlite3
from typing import Optional
from sqlalchemy import create_engine, text, MetaData
from sqlalchemy.engine import Engine
from langchain_community.utilities.sql_database import SQLDatabase


def make_engine(db_path: str) -> Engine:
    def creator():
        return sqlite3.connect(
            f"file:{db_path}?mode=ro",
            uri=True,
            check_same_thread=False,
        )
    return create_engine("sqlite:///", creator=creator, pool_pre_ping=True)


def list_tables(engine: Engine) -> list[str]:
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                "ORDER BY name"
            )
        ).fetchall()
    return [r[0] for r in rows]


def fetch_schema(engine: Engine, table_names: list[str]) -> dict[str, list[dict]]:
    schema: dict[str, list[dict]] = {}
    with engine.connect() as conn:
        for tn in table_names:
            rows = conn.execute(text(f'PRAGMA table_info("{tn}")')).fetchall()
            schema[tn] = [{"name": row[1], "type": row[2] or "TEXT"} for row in rows]
    return schema


def build_schema_context(tables: list[str], schema: dict[str, list[dict]]) -> str:
    lines = ["Available tables and their columns:"]
    for t in tables:
        cols = schema.get(t, [])
        col_text = ", ".join(f"{c['name']} ({c['type']})" for c in cols)
        lines.append(f"- {t}: {col_text}")
    return "\n".join(lines)


class FastSQLDatabase(SQLDatabase):
    def __init__(self, engine: Engine, schema_map: dict[str, list[dict]], include_tables: list[str]):
        self._schema_map = schema_map
        self._usable_tables = list(include_tables)
        super().__init__(
            engine=engine,
            metadata=MetaData(),
            include_tables=include_tables,
            lazy_table_reflection=True,
        )

    def get_usable_table_names(self):
        return list(self._usable_tables)

    def get_table_info(self, table_names: Optional[list[str] | str] = None) -> str:
        if not table_names:
            table_names = self._usable_tables
        if isinstance(table_names, str):
            table_names = [t.strip() for t in table_names.split(",") if t.strip()]
        out = []
        for tn in table_names:
            cols = self._schema_map.get(tn, [])
            if not cols:
                out.append(f"Table '{tn}' has columns: <not found>")
                continue
            col_text = ", ".join(f"{c['name']} ({c['type']})" for c in cols)
            out.append(f"Table '{tn}' has columns: {col_text}")
        return "\n\n".join(out)

    def get_table_info_no_throw(self, table_names: Optional[list[str] | str] = None) -> str:
        try:
            return self.get_table_info(table_names)
        except Exception:
            return ""
