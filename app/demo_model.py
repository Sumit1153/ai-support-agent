"""A keyword-based stand-in for the AI, so the project runs without an API key.

Used when MODEL=demo. It is NOT AI. Set a real model in .env for your demo.
"""
import json
import re


def pick_tool(text: str) -> tuple[str, dict] | None:
    """Choose a tool from keywords. Returns (tool name, arguments) or None."""
    low = text.lower()
    number = re.search(r"\b(\d{1,9})\b(?!\s*days?)", low)
    asks_policy = re.search(r"policy|how (long|many days)|can i return|how do refunds", low)
    wants_refund = re.search(r"refund|money back|return", low)
    asks_status = re.search(r"status|approved|where|track", low)
    if number and wants_refund and not asks_status and not asks_policy:
        return "request_refund", {"order_id": int(number[1]), "reason": text}
    if number and not asks_policy:
        return "get_order", {"order_id": int(number[1])}
    if re.search(r"\border(s|ed)?\b|bought|purchase", low) and not wants_refund:
        return "list_my_orders", {}
    return None


def reply_without_tool(text: str) -> str:
    if re.search(r"refund|return|money back|policy", text.lower()):
        return (
            "You can ask for a refund within 7 days of delivery, and a manager approves it. "
            "Tell me the order number, for example: refund order 1, it is damaged."
        )
    return "I can show your orders, check one order, or request a refund. What do you need?"


def describe_result(tool: str, raw: str) -> str:
    data = json.loads(raw)
    if isinstance(data, dict) and "error" in data:
        return data["error"]
    if tool == "list_my_orders":
        if not data:
            return "You have no orders yet."
        lines = [f"- Order {o['id']}: {o['item']}, Rs {o['amount_paise'] / 100:.2f}, {o['status']}" for o in data]
        return "Here are your orders:\n" + "\n".join(lines)
    if tool == "get_order":
        text = f"Order {data['id']} ({data['item']}) is {data['status']}."
        if data["refund_status"]:
            text += f" Refund request: {data['refund_status']}."
        return text
    return f"I sent refund request {data['request_id']} for {data['item']}. A manager will review it."
