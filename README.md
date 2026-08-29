# AI SQL Database Assistant

An agentic application that translates natural-language questions into SQL
queries over a live database, using the LangChain SQL toolkit pattern —
built as a working project, not a mockup.

> Ask "Who are the top 3 highest paid employees?" and it will inspect the
> schema, write and self-check a SQL query, run it, and answer in plain
> English while showing you the exact SQL it used.

## How it maps to the resume bullets

- **"Architected an agentic application that translates natural-language
  questions into SQL queries over a live database using the LangChain SQL
  toolkit"** → `agent.py` + `db_tools.py`. The agent decides, turn by turn,
  which tool to call next (list tables → inspect schema → write query →
  self-check → execute) rather than following a fixed script.
- **"Integrated database connectivity, SQL toolkits, and agent workflows to
  drive LLM-based query generation and execution"** → `db_tools.py` wraps a
  live database connection (SQLite for the demo, or a real SQL Server
  database — see below) as LangChain tools; `agent.py` wires those tools to
  an LLM via `create_agent`.
- **"Prioritizing safe, interpretable responses"** → `safety.py` rejects
  anything that isn't a single read-only `SELECT` *before* it reaches the
  database (see below), and `main.py` always prints the SQL that produced
  an answer, so nothing is a black box.

## Architecture

```
User question
     |
     v
  Agent (LLM + system prompt)  <-- LangChain create_agent
     |
     |-- list_tables         (what tables exist?)
     |-- get_schema           (what columns / sample rows?)
     |-- check_query          (LLM self-review of the SQL)
     |-- execute_query  ---->  safety.validate_query()  ---->  SQLite or SQL Server
     |                              |
     |                        rejects anything that
     |                        isn't a single SELECT
     v
  Plain-English answer + the SQL query that was actually run
```

`db_tools.py` supports both databases through one env var (`SQLSERVER_HOST`)
— nothing else in the code changes depending on which one is active.

## Why the safety layer matters

The agent's LLM is never given raw database access. Every query it wants to
run passes through `safety.validate_query()`, which:

- **Only allows `SELECT`** — any `INSERT` / `UPDATE` / `DELETE` / `DROP` /
  `ALTER` / etc. is rejected outright, with the reason returned to the
  agent (not a silent failure).
- **Blocks statement chaining** (`SELECT ...; DROP TABLE ...`), a classic
  injection pattern.
- **Caps result size** with an automatic `LIMIT`, so a broad question can't
  accidentally dump an entire table.

Try asking it *"Delete all employees in the Sales department"* — it's in
the example questions on purpose. The agent will attempt it, the query
will be rejected before it touches the database, and it will tell you why.

One honest caveat: this is an **application-level** guard, which is the
right scope for a portfolio project. In a production system you'd pair it
with a database user that only *has* SELECT permission in the first place
(defense in depth) — the README says so because that's the accurate,
complete picture, and it's a good thing to mention if an interviewer asks
"how would you productionize this."

## Project structure

```
ai-sql-database-assistant/
├── setup_database.py    # creates & seeds the sample SQLite DB
├── safety.py             # query validation — the safety layer
├── db_tools.py            # LangChain tools + SQLite/SQL Server connection switch
├── agent.py               # builds the agent: LLM + tools + system prompt
├── main.py                 # CLI chat loop
├── app.py                   # web front-end (Streamlit) — same agent, just a UI on top
├── .streamlit/config.toml    # theme for the web app
├── requirements.txt
└── .env.example
```

## Setup

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Create the sample database**
   ```bash
   python setup_database.py
   ```
   This creates `company.db` — a small company schema (departments,
   employees, projects, employee_projects) with seed data, so you have
   something realistic to query immediately.

3. **Configure an LLM provider**

   Copy `.env.example` to `.env` and fill in ONE provider's API key, e.g.:
   ```
   GOOGLE_API_KEY=your-key-here
   MODEL_NAME=google_genai:gemini-2.5-flash
   ```
   Google's Gemini API has a genuine free tier for Flash-class models,
   which makes it a reasonable default for a portfolio project — no
   payment required to get started. OpenAI and Anthropic work the same
   way if you'd rather use those (see the comments in `.env.example`).

4. **Run it**

   As a command-line tool:
   ```bash
   python main.py
   ```
   Type `examples` to see sample questions, or ask your own.

   Or as a web app, in your browser:
   ```bash
   streamlit run app.py
   ```
   This opens at `http://localhost:8501`. It's the same agent and the
   same safety checks as the CLI — `app.py` only adds a UI: a schema
   browser in the sidebar, example-question buttons, and a live
   "✓ verified" / "✕ rejected" badge under every SQL query so the
   safety layer is something you can *see* working, not just a claim
   in this README.

## Connecting to SQL Server

By default the project uses the bundled SQLite demo database. To point it
at a real SQL Server database instead — no code changes needed, just
environment variables:

1. **Install the ODBC driver** (this is a system-level install, separate
   from anything `pip` handles):
   - **Windows**: download and run the installer for "ODBC Driver 18 for
     SQL Server" from Microsoft's site.
   - **Linux**: Microsoft's driver isn't in the default package
     repositories — you add Microsoft's own repo first, then
     `apt install msodbcsql18` (exact commands differ slightly by
     distribution; Microsoft's install docs cover Ubuntu/Debian/RHEL).
   - **macOS**: available via Homebrew (`brew install msodbcsql18`).

2. **Install pyodbc**:
   ```bash
   pip install pyodbc
   ```
   On Windows this just works. On Linux, if `import pyodbc` fails with an
   error mentioning `libodbc.so`, you're missing the system-level unixODBC
   library — install it first (`sudo apt-get install unixodbc unixodbc-dev`
   on Debian/Ubuntu), then reinstall pyodbc.

3. **Set the connection details** in `.env`:
   ```
   SQLSERVER_HOST=localhost\SQLEXPRESS
   SQLSERVER_DATABASE=YourDatabaseName
   ```
   Leave `SQLSERVER_USER` / `SQLSERVER_PASSWORD` blank to connect with
   Windows Authentication (the common case for a local SQL Server Express
   instance), or fill them in for SQL Server Authentication.

4. **Run it as usual** — `python main.py` or `streamlit run app.py`. Just
   setting `SQLSERVER_HOST` is what switches `db_tools.py` from SQLite to
   SQL Server; `safety.py` and `agent.py` automatically adjust too (SQL
   Server uses `SELECT TOP n` instead of `LIMIT`, and the agent's system
   prompt is generated with the correct dialect built in).

One real thing worth knowing: **use a database login that only has SELECT
permission** on the tables you want queryable, rather than a login with
full read/write access. `safety.py` is a strong application-level guard,
but pairing it with a database-level permission restriction is what
actual defense-in-depth looks like — and it's an easy, concrete thing to
set up and mention in an interview.

## Example session

```
You: How many employees are in each department?

Assistant: Engineering has 6 employees, Sales has 3, Marketing has 2,
Human Resources has 2, and Finance has 2.

SQL used:
  SELECT d.name, COUNT(*) AS employee_count FROM employees e
  JOIN departments d ON e.department_id = d.id
  GROUP BY d.name ORDER BY employee_count DESC;
```

## Deploying the web app for free

Once `app.py` runs locally and the project is pushed to GitHub (see the
deployment guide from earlier in this project), you can put it online at
no cost:

1. Go to **share.streamlit.io** and sign in with your GitHub account.
2. Click **New app**, pick this repository and branch, and set the main
   file path to `app.py`.
3. Open **Advanced settings → Secrets** and paste in what would normally
   be in your `.env` file, e.g.:
   ```
   GOOGLE_API_KEY = "your-key-here"
   MODEL_NAME = "google_genai:gemini-2.5-flash"
   ```
   (`.env` itself is gitignored and never gets pushed to GitHub — Secrets
   is how the hosted app gets its API key instead.)
4. Click **Deploy**. You'll get a public `*.streamlit.app` URL — that's
   the link to put in your resume/portfolio.

Two things worth knowing about the free tier: the app gets modest
resources (about 1GB RAM), and it goes to sleep after long periods with
no visitors, waking back up (with a short delay) the next time someone
opens the link. Both are fine for a portfolio demo.

### If you're deploying with SQL Server, not SQLite

There's one thing worth being upfront about, since it trips people up:
**a SQL Server running on your own laptop is not reachable from Streamlit
Community Cloud.** Their servers can't reach into your home network — this
has nothing to do with the code, it's just how the internet works. So:

- **Good news**: Streamlit Community Cloud actually ships with the SQL
  Server ODBC driver built into their container image already — per
  their own docs, you genuinely just add `pyodbc` to `requirements.txt`
  and it works, no extra driver installation needed on their end.
- **The real constraint is reachability, not the driver.** If
  `SQLSERVER_HOST` points at `localhost` or your home network, the
  *deployed* app can't reach it, even though it works perfectly on your
  own machine.

Two honest paths forward, depending on what you actually want:

- **For interviews and local development** (the most common case): keep
  using SQL Server locally. It's genuinely useful to be able to say "yes,
  this runs against a real SQL Server" and demo it live from your own
  laptop — that's arguably a stronger signal than a public link anyway.
- **For a public, always-on demo link**: either keep the *deployed*
  version pointed at the bundled SQLite database (perfectly legitimate —
  plenty of portfolio demos use a sample dataset) while using SQL Server
  locally, or move your database to somewhere with a public endpoint,
  like Azure SQL Database's free tier, and point `SQLSERVER_HOST` at that
  instead of `localhost`.

## Extending this project further

A few directions worth exploring if you want to go beyond this (and
these are good things to mention as "next steps" in an interview):

- **Human-in-the-loop approval**: LangChain has built-in middleware
  (`HumanInTheLoopMiddleware`) to pause before `execute_query` runs and
  require explicit approval — useful for a higher-stakes database.
- **Add Postgres/MySQL as a third dialect**: the SQL Server support in
  `db_tools.py` is a template for this — add a branch to `_connect()`,
  and update `enforce_row_limit()` in `safety.py` if the dialect needs
  different row-limiting syntax (Postgres/MySQL both use `LIMIT`, same
  as SQLite, so that part's actually already covered).
- **Connection pooling**: right now every tool call opens and closes its
  own connection, which is simple and fine for a demo, but a production
  system would keep a pooled connection open (e.g. via SQLAlchemy) rather
  than reconnecting on every query.

## Notes on this build

This was built and tested end-to-end with a real SQLite database, real
LangChain tool calls, and a working safety layer — including the
dialect-switching logic (`enforce_row_limit` producing correct `TOP` vs
`LIMIT` syntax, and the SQL Server connection-string branches in
`_connect()`) which was verified structurally, since this build
environment has no actual SQL Server to connect to. `app.py` was verified
with Streamlit's own testing harness — it boots with zero exceptions and
the sidebar correctly pulls live schema from the database.

