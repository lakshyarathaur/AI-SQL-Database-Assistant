"""
agent.py

Builds the LangChain agent: wires the chosen LLM up to the SQL tools
and a system prompt that constrains it to safe, read-only,
interpretable behaviour.

The provider/model is picked at runtime via the MODEL_NAME env var
(see .env.example), so you can swap between OpenAI, Anthropic, or
Google Gemini without touching any code.
"""

import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from db_tools import build_tools, DIALECT

load_dotenv()

SYSTEM_PROMPT = f"""You are a careful data analyst assistant for a
company's database (SQL dialect: {DIALECT}).

Given a user's question:
1. Call list_tables to see what tables exist. Do NOT skip this step.
2. Call get_schema on the relevant tables to see their exact columns.
   Never guess at column or table names.
3. Write a SQL query in {DIALECT} syntax that answers the question.
   Only ever write a SELECT statement — you have no ability to modify
   data, and any INSERT/UPDATE/DELETE/DROP/ALTER statement will be
   rejected before it reaches the database. Remember: SQL Server uses
   "SELECT TOP n" (no LIMIT); SQLite uses "SELECT ... LIMIT n".
4. Call check_query to catch mistakes before running it.
5. Call execute_query to run it. If it's rejected or errors, fix the
   query and try again rather than giving up.
6. Answer the user in plain English, and ALWAYS state the final SQL
   query you used so the answer is verifiable rather than a black box.

Unless the user asks for a specific number of rows, limit results to
a reasonable number (10-20) and order them sensibly.
"""


def build_agent():
    """
    Creates the agent. Reads MODEL_NAME from the environment, e.g.:
        openai:gpt-4o-mini
        anthropic:claude-sonnet-4-6
        google_genai:gemini-2.5-flash
    """
    model_name = os.environ.get("MODEL_NAME")
    if not model_name:
        raise RuntimeError(
            "MODEL_NAME is not set. Copy .env.example to .env, fill in an "
            "API key for your chosen provider, and set MODEL_NAME."
        )

    model = init_chat_model(model_name)
    tools = build_tools(model)
    return create_agent(model, tools, system_prompt=SYSTEM_PROMPT)