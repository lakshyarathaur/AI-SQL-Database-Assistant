"""
app.py

A web front-end for the AI SQL Database Assistant. This is a UI layer
only — it reuses the exact same agent, tools, and safety.py checks
from the CLI (main.py / agent.py / db_tools.py). Nothing about how
queries are validated or executed changes between the two.

Run locally:
    streamlit run app.py

Deploy free at streamlit.io by connecting this GitHub repo and
pointing it at app.py.
"""

import streamlit as st
from dotenv import load_dotenv
from langchain_core.messages import ToolMessage

from agent import build_agent
from db_tools import list_tables, get_schema
from main import EXAMPLE_QUESTIONS

load_dotenv()

st.set_page_config(
    page_title="AI SQL Database Assistant",
    page_icon="\u25c8",
    layout="wide",
)


st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=IBM+Plex+Sans:wght@400;500&family=IBM+Plex+Mono:wght@400;500&display=swap');

html, body, [class*="css"] { font-family: 'IBM Plex Sans', sans-serif; }
h1, h2, h3 { font-family: 'Space Grotesk', sans-serif !important; letter-spacing: -0.01em; }

.stApp { background-color: #0F1419; }
section[data-testid="stSidebar"] { background-color: #161D27; border-right: 1px solid #232B36; }
section[data-testid="stSidebar"] * { color: #C7CFDA; }

code, .stCodeBlock, pre, pre code { font-family: 'IBM Plex Mono', monospace !important; }

.verified-badge, .rejected-badge {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 3px 10px; border-radius: 999px;
    font-family: 'IBM Plex Mono', monospace; font-size: 0.75rem;
    margin: 6px 0 2px 0;
}
.verified-badge {
    background: rgba(110, 231, 183, 0.12); color: #6EE7B7;
    border: 1px solid rgba(110, 231, 183, 0.35);
}
.rejected-badge {
    background: rgba(248, 113, 113, 0.12); color: #F87171;
    border: 1px solid rgba(248, 113, 113, 0.35);
}

div[data-testid="stSidebar"] button {
    text-align: left !important; background: #1A2129 !important;
    border: 1px solid #262E39 !important; color: #C7CFDA !important;
    font-size: 0.85rem !important;
}
</style>
""", unsafe_allow_html=True)


def extract_query_details(result):
    """Pair each execute_query call with its result, so the UI can show
    a verified/rejected badge next to the SQL that was actually run."""
    sql_by_call_id = {}
    details = []
    for message in result["messages"]:
        for call in getattr(message, "tool_calls", None) or []:
            if call.get("name") == "execute_query":
                sql_by_call_id[call.get("id")] = call["args"].get("sql", "")
        if isinstance(message, ToolMessage) and message.name == "execute_query":
            sql = sql_by_call_id.get(message.tool_call_id, "")
            rejected = str(message.content).startswith("REJECTED")
            details.append({"sql": sql, "rejected": rejected})
    return details


@st.cache_resource(show_spinner=False)
def get_agent():
    return build_agent()


agent = None
agent_error = None
try:
    agent = get_agent()
except Exception as e:  # missing MODEL_NAME / API key, etc.
    agent_error = str(e)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_question" not in st.session_state:
    st.session_state.pending_question = None


def ask(question: str):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.spinner("Querying the database..."):
        result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    st.session_state.messages.append({
        "role": "assistant",
        "content": result["messages"][-1].content,
        "queries": extract_query_details(result),
    })


# ---------------------------------------------------------------------------
# Sidebar — schema browser (works even without an API key) + examples
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### \u25c8 Database schema")
    try:
        tables = [t.strip() for t in list_tables.invoke({}).split(",") if t.strip()]
        for t in tables:
            with st.expander(t):
                st.code(get_schema.invoke({"table_names": t}), language="sql")
    except FileNotFoundError:
        st.warning("Run `python setup_database.py` first.")

    st.markdown("### Try asking")
    for eq in EXAMPLE_QUESTIONS:
        if st.button(eq, key=f"ex_{eq}", use_container_width=True, disabled=agent is None):
            st.session_state.pending_question = eq
            st.rerun()

    st.markdown("---")
    st.caption(
        "**How it stays safe** — every query is checked before it runs; "
        "only read-only SELECT statements are allowed. The last example "
        "question above is there to show a query get rejected."
    )

# ---------------------------------------------------------------------------
# Main area
# ---------------------------------------------------------------------------
st.markdown("## \u25c8 AI SQL Database Assistant")
st.caption("Ask questions in plain English — every answer shows the exact SQL that produced it.")

if agent_error:
    st.warning(
        f"Not configured yet ({agent_error}). Copy `.env.example` to `.env`, "
        "add an API key, and restart the app."
    )

if st.session_state.pending_question:
    q = st.session_state.pending_question
    st.session_state.pending_question = None
    ask(q)
    st.rerun()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])
        for q in msg.get("queries", []):
            st.code(q["sql"], language="sql")
            if q["rejected"]:
                st.markdown('<span class="rejected-badge">\u2715 rejected — not a safe SELECT</span>', unsafe_allow_html=True)
            else:
                st.markdown('<span class="verified-badge">\u2713 read-only query verified</span>', unsafe_allow_html=True)

user_input = st.chat_input(
    "Ask a question about the company database...",
    disabled=agent is None,
)
if user_input:
    ask(user_input)
    st.rerun()