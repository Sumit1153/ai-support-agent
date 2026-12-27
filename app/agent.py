"""The LangGraph agent.

    START -> model -> (tool needed?) -> tools -> model -> ... -> END
"""
import json
import os
import uuid
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from . import demo_model, services

MODEL = os.getenv("MODEL", "demo")

SYSTEM_PROMPT = """You are a support agent for an online shop. Be short and friendly.
Rules:
- Use the tools for every fact about orders. Never guess.
- Amounts are in paise. Divide by 100 and show rupees.
- Refunds are possible within 7 days of delivery. You can only send a request; a manager decides.
- Call request_refund only when the customer clearly asks for a refund and you know the order
  number and the reason. If either is missing, ask for it.
- Never say a refund is approved unless a tool result says so.
- Politely decline anything that is not about the shop."""


class State(TypedDict):
    messages: Annotated[list, add_messages]


def make_tools(user_id: int) -> list:
    """Tools for ONE customer.

    user_id comes from the login, and the AI never sees or chooses it. So even a
    tricked AI cannot open another customer's orders.
    """

    @tool
    def list_my_orders() -> list:
        """List all orders of the current customer."""
        return services.list_orders(user_id)

    @tool
    def get_order(order_id: int) -> dict:
        """Get the status, delivery date and refund status of one order."""
        return services.get_order(user_id, order_id)

    @tool
    def request_refund(order_id: int, reason: str) -> dict:
        """Send a refund request for one order to a manager for approval."""
        return services.request_refund(user_id, order_id, reason)

    return [list_my_orders, get_order, request_refund]


def _demo_answer(messages: list) -> AIMessage:
    last = messages[-1]
    if isinstance(last, ToolMessage):
        return AIMessage(content=demo_model.describe_result(last.name, last.content))
    choice = demo_model.pick_tool(last.content)
    if choice is None:
        return AIMessage(content=demo_model.reply_without_tool(last.content))
    name, args = choice
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": uuid.uuid4().hex}])


def make_model(tools: list):
    """Return a function: list of messages -> AIMessage."""
    if MODEL == "demo":
        return _demo_answer
    from langchain.chat_models import init_chat_model

    llm = init_chat_model(MODEL).bind_tools(tools)
    return lambda messages: llm.invoke([SystemMessage(SYSTEM_PROMPT), *messages])


def build_graph(user_id: int):
    tools = make_tools(user_id)
    tools_by_name = {t.name: t for t in tools}
    ask_model = make_model(tools)

    def model_node(state: State) -> dict:
        return {"messages": [ask_model(state["messages"])]}

    def tools_node(state: State) -> dict:
        results = []
        for call in state["messages"][-1].tool_calls:
            try:
                output = tools_by_name[call["name"]].invoke(call["args"])
            except Exception as error:  # bad arguments from the AI: let it see and retry
                output = {"error": f"Tool failed: {type(error).__name__}"}
            services.log_step(user_id, call["name"], call["args"], output)
            results.append(
                ToolMessage(content=json.dumps(output), name=call["name"], tool_call_id=call["id"])
            )
        return {"messages": results}

    def needs_tool(state: State) -> str:
        return "tools" if state["messages"][-1].tool_calls else END

    graph = StateGraph(State)
    graph.add_node("model", model_node)
    graph.add_node("tools", tools_node)
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", needs_tool, ["tools", END])
    graph.add_edge("tools", "model")
    return graph.compile()


def text_of(message) -> str:
    """Some models return a plain string, others a list of blocks."""
    if isinstance(message.content, str):
        return message.content
    parts = [b if isinstance(b, str) else b.get("text", "") for b in message.content]
    return "".join(parts)


def chat(user_id: int, text: str) -> str:
    history = [
        HumanMessage(content=m["content"]) if m["role"] == "user" else AIMessage(content=m["content"])
        for m in services.recent_messages(user_id, limit=10)
    ]
    result = build_graph(user_id).invoke(
        {"messages": [*history, HumanMessage(content=text)]},
        {"recursion_limit": 12},  # stops an endless model -> tool loop
    )
    answer = text_of(result["messages"][-1]) or "Sorry, I could not answer that."
    services.save_message(user_id, "user", text)
    services.save_message(user_id, "assistant", answer)
    return answer
