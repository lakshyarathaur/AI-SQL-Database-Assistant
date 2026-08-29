"""
safety.py

A small, explicit safety layer that sits between the LLM agent and
the database. The agent is only ever allowed to run read-only SELECT
queries against the data — nothing that could modify or damage it.

This is what "prioritizing safe, interpretable responses" means in
practice here: every query the model wants to run is checked in this
file BEFORE it touches the database, and the rejection reason is
returned so both the agent and the user can see exactly why a query
was blocked (interpretable, not a silent failure).

This file is dialect-agnostic on purpose — validate_query() looks at
keywords, not database-specific syntax, so it applies the same rules
whether db_tools.py is talking to the bundled SQLite demo or a real
SQL Server database. Only enforce_row_limit() needs to know the
dialect, since SQL Server's row-limiting syntax (TOP) differs from
SQLite/most others (LIMIT).

Note: this is an application-level guard, appropriate for a demo /
portfolio project. In a production system you would pair this with a
database user that only has SELECT permission in the first place
(defense in depth), rather than relying on this check alone.
"""

import re

# Statement types that must never reach the database. Covers SQLite
# and SQL Server (T-SQL) keywords — harmless to check for both
# regardless of which database is actually connected.
BLOCKED_KEYWORDS = [
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
    "TRUNCATE", "REPLACE", "MERGE", "ATTACH", "DETACH", "PRAGMA",
    "GRANT", "REVOKE", "EXEC", "EXECUTE", "VACUUM",
]

DEFAULT_ROW_LIMIT = 200


def validate_query(sql: str):
    """
    Checks a candidate SQL string before execution.

    Returns (is_safe: bool, reason: str). reason is empty when safe,
    otherwise it explains exactly why the query was rejected.
    """
    if not sql or not sql.strip():
        return False, "Empty query."

    cleaned = sql.strip().rstrip(";")

    # Block statement chaining, e.g. "SELECT 1; DROP TABLE employees;"
    if ";" in cleaned:
        return False, "Multiple statements are not allowed — only a single SELECT is permitted."

    first_word = cleaned.split()[0].upper()
    if first_word != "SELECT":
        return False, f"Only SELECT statements are allowed (got '{first_word}')."

    upper_sql = cleaned.upper()
    for keyword in BLOCKED_KEYWORDS:
        # \b word boundaries so e.g. "created_at" doesn't false-trigger on CREATE
        if re.search(rf"\b{keyword}\b", upper_sql):
            return False, f"Query contains a blocked keyword: {keyword}."

    return True, ""


def enforce_row_limit(sql: str, dialect: str = "sqlite", max_rows: int = DEFAULT_ROW_LIMIT) -> str:
    """
    Caps the number of rows a query can return, so a broad question
    can never accidentally pull back an entire table. The syntax for
    this differs by dialect:

    - SQL Server: TOP goes right after SELECT (there is no LIMIT).
    - SQLite (and most others): LIMIT goes at the end of the query.
    """
    if dialect == "mssql":
        if re.search(r"\bTOP\s+\d+\b", sql, re.IGNORECASE):
            return sql
        return re.sub(
            r"(?i)^(\s*SELECT\s+)(DISTINCT\s+)?",
            lambda m: f"{m.group(1)}{m.group(2) or ''}TOP {max_rows} ",
            sql,
            count=1,
        )

    if re.search(r"\bLIMIT\b", sql, re.IGNORECASE):
        return sql
    return sql.rstrip().rstrip(";") + f" LIMIT {max_rows};"