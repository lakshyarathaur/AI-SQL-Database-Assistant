"""
db_tools.py

LangChain tools that give the agent controlled access to the
database. execute_query is the only tool that can run arbitrary SQL,
and it always routes through safety.validate_query first — the agent
never gets a direct line to the database driver.

Supports two backends, switched by environment variables (see
.env.example):
  - SQLite (default) — the bundled company.db demo database.
  - SQL Server — set SQLSERVER_HOST to point this at a real database.

This is hand-rolled against the native drivers (sqlite3 / pyodbc)
rather than built on langchain-community's SQLDatabase utility class.
That was a deliberate choice, not an oversight: langchain-community
was sunset in 2026 and is no longer maintained, and LangChain's own
current guidance is to implement tools directly against the database
driver rather than depend on that package.
"""

import os
from pathlib import Path

from langchain.tools import tool

from safety import validate_query, enforce_row_limit

DB_PATH = Path(__file__).parent / "company.db"

# Presence of SQLSERVER_HOST is what decides which backend is used.
DIALECT = "mssql" if os.environ.get("SQLSERVER_HOST") else "sqlite"


def _connect():
    if DIALECT == "mssql":
        import pyodbc  # imported lazily so SQLite-only users don't need it installed

        driver = os.environ.get("SQLSERVER_DRIVER", "ODBC Driver 18 for SQL Server")
        server = os.environ["SQLSERVER_HOST"]
        database = os.environ["SQLSERVER_DATABASE"]
        username = os.environ.get("SQLSERVER_USER")
        password = os.environ.get("SQLSERVER_PASSWORD")
        trust_cert = os.environ.get("SQLSERVER_TRUST_CERT", "yes")

        if username and password:
            conn_str = (
                f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};"
                f"UID={username};PWD={password};TrustServerCertificate={trust_cert};"
            )
        else:
            # No username/password set -> assume Windows/trusted authentication.
            conn_str = (
                f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};"
                f"Trusted_Connection=yes;TrustServerCertificate={trust_cert};"
            )
        return pyodbc.connect(conn_str)

    import sqlite3

    if not DB_PATH.exists():
        raise FileNotFoundError(
            "company.db not found — run `python setup_database.py` first."
        )
    return sqlite3.connect(DB_PATH)


def _list_tables_from_cursor(cursor):
    if DIALECT == "mssql":
        cursor.execute(
            "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'"
        )
    else:
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    return {row[0] for row in cursor.fetchall() if not str(row[0]).startswith("sqlite_")}


@tool
def list_tables() -> str:
    """Return a comma-separated list of tables in the database."""
    try:
        con = _connect()
    except Exception as e:
        return f"Error: could not connect to the database ({e})"
    try:
        return ", ".join(sorted(_list_tables_from_cursor(con.cursor())))
    finally:
        con.close()


@tool
def get_schema(table_names: str) -> str:
    """
    Return the columns and 3 sample rows for the given comma-separated
    tables. Always call list_tables first to confirm the table names
    exist before calling this.
    Example input: "employees, departments"
    """
    try:
        con = _connect()
    except Exception as e:
        return f"Error: could not connect to the database ({e})"
    try:
        cursor = con.cursor()
        valid_tables = _list_tables_from_cursor(cursor)

        chunks = []
        for raw_name in table_names.split(","):
            name = raw_name.strip()
            if name not in valid_tables:
                chunks.append(f"Error: table '{name}' does not exist.")
                continue

            if DIALECT == "mssql":
                cursor.execute(
                    "SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_NAME = ? ORDER BY ORDINAL_POSITION",
                    (name,),
                )
                columns = [f"{row[0]} ({row[1]})" for row in cursor.fetchall()]
                sample_sql = f"SELECT TOP 3 * FROM [{name}]"
            else:
                cursor.execute(f'PRAGMA table_info("{name}")')
                columns = [f"{row[1]} ({row[2]})" for row in cursor.fetchall()]
                sample_sql = f'SELECT * FROM "{name}" LIMIT 3'

            chunks.append(f"Table: {name}\nColumns: {', '.join(columns)}")

            cursor.execute(sample_sql)
            sample = cursor.fetchall()
            if sample:
                cols = [d[0] for d in cursor.description]
                preview = "\n".join("\t".join(str(v) for v in r) for r in sample)
                chunks.append(f"Sample rows:\n{chr(9).join(cols)}\n{preview}")

        return "\n\n".join(chunks)
    finally:
        con.close()


@tool
def execute_query(sql: str) -> str:
    """
    Run a read-only SQL SELECT query against the database and return
    the results. Only SELECT statements are permitted — anything else
    is rejected before it reaches the database, with a reason. If you
    get an error or a rejection, fix the query and try again.
    """
    is_safe, reason = validate_query(sql)
    if not is_safe:
        return f"REJECTED — {reason}"

    safe_sql = enforce_row_limit(sql, DIALECT)

    try:
        con = _connect()
    except Exception as e:
        return f"Error: could not connect to the database ({e})"
    try:
        cursor = con.cursor()
        cursor.execute(safe_sql)
        rows = cursor.fetchall()
        if not rows:
            return "Query ran successfully but returned no rows."
        cols = [d[0] for d in cursor.description]
        results = [dict(zip(cols, r)) for r in rows]
        return str(results)
    except Exception as e:
        return f"SQL error: {e}"
    finally:
        con.close()


def build_tools(model):
    """
    Builds the full tool list, including check_query — which needs a
    reference to the LLM, so it's created here rather than at import
    time like the other (stateless) tools.
    """

    @tool
    def check_query(sql: str) -> str:
        """
        Ask the model to double-check a SQL query for common mistakes
        (bad joins, wrong quoting, NOT IN with NULLs, mismatched
        types) before it is executed. Always call this before
        execute_query. Reply is the corrected SQL only.
        """
        prompt = (
            f"Double-check this {DIALECT} SQL query for mistakes such as "
            "incorrect joins, wrong quoting of identifiers, NOT IN with NULL "
            "values, or data type mismatches. If it's wrong, rewrite it. "
            f"Reply with ONLY the corrected SQL query, nothing else.\n\nQuery:\n{sql}"
        )
        response = model.invoke(prompt)
        return response.text.strip()

    return [list_tables, get_schema, check_query, execute_query]