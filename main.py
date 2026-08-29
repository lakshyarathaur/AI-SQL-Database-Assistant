"""
main.py

Command-line entry point for the AI SQL Database Assistant.

    python setup_database.py   # once
    python main.py              # then chat
"""

from agent import build_agent

EXAMPLE_QUESTIONS = [
    "How many employees are in each department?",
    "Who are the top 3 highest paid employees?",
    "Which projects are still in progress, and which department owns each?",
    "What's the average salary in Engineering vs Sales?",
    "List everyone who worked on the Mobile App Launch project.",
    "Delete all employees in the Sales department.",  # try this — it should be rejected
]


def extract_sql_calls(result):
    """Pull out every execute_query call the agent made, so the user
    can see exactly what SQL produced the final answer."""
    queries = []
    for message in result["messages"]:
        for call in getattr(message, "tool_calls", None) or []:
            if call.get("name") == "execute_query":
                queries.append(call["args"].get("sql", ""))
    return queries


def main():
    print("AI SQL Database Assistant — ask questions about the company database.")
    print("Type 'examples' for sample questions, or 'quit' to exit.\n")

    agent = build_agent()

    while True:
        question = input("You: ").strip()
        if not question:
            continue
        if question.lower() in {"quit", "exit"}:
            break
        if question.lower() == "examples":
            for q in EXAMPLE_QUESTIONS:
                print(f"  - {q}")
            continue

        result = agent.invoke({"messages": [{"role": "user", "content": question}]})
        final_message = result["messages"][-1]

        print("\nAssistant:", final_message.content)

        queries = extract_sql_calls(result)
        if queries:
            print("\nSQL used:")
            for q in queries:
                print(f"  {q}")
        print()


if __name__ == "__main__":
    main()
