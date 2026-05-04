import re
from collections import OrderedDict
from typing import Optional

import sqlglot
from sqlglot import expressions as exp


_DESTRUCTIVE_RE = re.compile(
    r"\b(UPDATE|INSERT|DELETE|DROP|ALTER|TRUNCATE|MERGE|CREATE|REPLACE|ATTACH|DETACH|PRAGMA)\b",
    re.IGNORECASE,
)
_SELECT_START_RE = re.compile(r"^\s*(SELECT|WITH)\b", re.IGNORECASE)


def is_destructive_sql(sql: str) -> bool:
    return bool(sql and _DESTRUCTIVE_RE.search(sql))


def is_select_only(sql: str) -> bool:
    if not sql:
        return False
    if not _SELECT_START_RE.search(sql):
        return False
    return not is_destructive_sql(sql)


def extract_tables(sql: str) -> list[str]:
    if not sql:
        return []
    try:
        parsed = sqlglot.parse_one(sql, dialect="sqlite")
        return list(OrderedDict.fromkeys(t.name for t in parsed.find_all(exp.Table)))
    except Exception:
        found = re.findall(r"\b(?:FROM|JOIN)\s+([A-Za-z0-9_]+)", sql, re.IGNORECASE)
        return list(OrderedDict.fromkeys(found))


def validate_sql(
    sql: str,
    allowed_tables: list[str],
    schema_map: dict[str, list[dict]],
) -> tuple[bool, str]:
    if not is_select_only(sql):
        return False, "Only SELECT statements are allowed."
    try:
        parsed = sqlglot.parse_one(sql, dialect="sqlite")
    except Exception as e:
        return False, f"SQL parse error: {e}"

    allowed_lower = {t.lower() for t in allowed_tables}
    for t in parsed.find_all(exp.Table):
        if t.name.lower() not in allowed_lower:
            return False, f"Table '{t.name}' is not allowed."

    schema_lower = {
        tn.lower(): {c["name"].lower() for c in cols}
        for tn, cols in schema_map.items()
    }
    for col in parsed.find_all(exp.Column):
        if col.table:
            tk = col.table.lower()
            if tk in schema_lower and col.name.lower() not in schema_lower[tk]:
                return False, f"Column '{col.name}' not found on '{col.table}'."
    return True, ""


_FOLLOWUP_PATTERNS = [
    r"^for\s+\d{4}$",
    r"^only\s+[a-z0-9 _-]{1,50}$",
    r"^sort\s+(asc|desc|ascending|descending).*$",
    r"^what\s+about\s+[a-z0-9 _-]{1,50}$",
    r"^and\s+[a-z0-9 _-]{1,50}$",
    r"^same\s+for\s+[a-z0-9 _-]{1,50}$",
    r"^now\s+for\s+[a-z0-9 _-]{1,50}$",
]


def looks_like_simple_followup(query: str) -> bool:
    q = re.sub(r"\s+", " ", query.lower().strip())
    if not q:
        return False
    if len(q.split()) <= 4:
        return True
    return any(re.fullmatch(p, q) for p in _FOLLOWUP_PATTERNS)


def apply_simple_rewrite(previous_sql: str, followup: str) -> Optional[str]:
    q = re.sub(r"\s+", " ", followup.lower().strip())
    sql = previous_sql.strip().rstrip(";")

    m = re.fullmatch(r"for\s+(\d{4})", q)
    if m:
        target = int(m.group(1))
        years = re.findall(r"\b((?:19|20)\d{2})\b", sql)
        if not years:
            return None
        base = min(int(y) for y in years)
        delta = target - base
        if delta == 0:
            return sql
        return re.sub(
            r"\b(?:19|20)\d{2}\b",
            lambda mo: str(int(mo.group(0)) + delta),
            sql,
        )

    if re.fullmatch(r"sort\s+(asc|ascending)", q):
        sql = re.sub(r"\s+ORDER\s+BY\s+.+$", "", sql, flags=re.IGNORECASE | re.DOTALL)
        return f"{sql}\nORDER BY 1 ASC"
    if re.fullmatch(r"sort\s+(desc|descending)", q):
        sql = re.sub(r"\s+ORDER\s+BY\s+.+$", "", sql, flags=re.IGNORECASE | re.DOTALL)
        return f"{sql}\nORDER BY 1 DESC"

    return None
