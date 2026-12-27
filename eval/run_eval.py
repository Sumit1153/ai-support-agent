"""Check the agent's FIRST decision for each question.

Run:  python -m eval.run_eval
It only looks at which tool the model picks. No tool is run, so no data changes.
"allowed" lists every acceptable first step; null means "answer without a tool".
"""
import json
import time
from pathlib import Path

from langchain_core.messages import HumanMessage

from app import agent

PAUSE = 0 if agent.MODEL == "demo" else 5  # free plans limit requests per minute


def main() -> None:
    questions = json.loads((Path(__file__).parent / "questions.json").read_text())
    ask = agent.make_model(agent.make_tools(user_id=0))
    passed = 0
    for q in questions:
        calls = ask([HumanMessage(content=q["question"])]).tool_calls
        tool = calls[0]["name"] if calls else None
        ok = tool in q["allowed"]
        if ok and tool and q["order_id"] is not None:
            ok = calls[0]["args"].get("order_id") == q["order_id"]
        passed += ok
        if not ok:
            print(f"FAIL  {q['question']!r}: picked {tool}, allowed {q['allowed']}")
        time.sleep(PAUSE)
    print(f"\nModel: {agent.MODEL}\nPassed {passed} of {len(questions)} ({passed / len(questions):.0%})")


if __name__ == "__main__":
    main()
