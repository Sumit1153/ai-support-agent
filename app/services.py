"""Business rules and SQL.

The refund rules live HERE, not in the AI prompt. A prompt can be talked
around; this code cannot.
"""
import json

from .db import pool

REFUND_DAYS = 7


def list_orders(user_id: int) -> list[dict]:
    with pool.connection() as conn:
        return conn.execute(
            "SELECT id, item, amount_paise, status, ordered_at::date::text AS ordered_on "
            "FROM orders WHERE user_id = %s ORDER BY id",
            (user_id,),
        ).fetchall()


def get_order(user_id: int, order_id: int) -> dict:
    # "AND o.user_id" stops a customer from reading someone else's order.
    with pool.connection() as conn:
        order = conn.execute(
            "SELECT o.id, o.item, o.amount_paise, o.status, "
            "o.ordered_at::date::text AS ordered_on, o.delivered_at::date::text AS delivered_on, "
            "(SELECT r.status FROM refund_requests r WHERE r.order_id = o.id "
            " ORDER BY r.id DESC LIMIT 1) AS refund_status "
            "FROM orders o WHERE o.id = %s AND o.user_id = %s",
            (order_id, user_id),
        ).fetchone()
    return order or {"error": f"You have no order number {order_id}."}


def request_refund(user_id: int, order_id: int, reason: str) -> dict:
    """Create a PENDING request. Only a manager can approve it."""
    with pool.connection() as conn:
        # FOR UPDATE locks the order, so two requests are handled one after the other.
        order = conn.execute(
            "SELECT item, status, "
            "delivered_at >= now() - %s * interval '1 day' AS in_time "
            "FROM orders WHERE id = %s AND user_id = %s FOR UPDATE",
            (REFUND_DAYS, order_id, user_id),
        ).fetchone()
        if not order:
            return {"error": f"You have no order number {order_id}."}
        if order["status"] == "refunded":
            return {"error": "This order is already refunded."}
        if order["status"] != "delivered":
            return {"error": "Only delivered orders can be refunded."}
        if not order["in_time"]:
            return {"error": f"The {REFUND_DAYS}-day refund period is over."}
        if conn.execute(
            "SELECT 1 AS x FROM refund_requests WHERE order_id = %s AND status = 'pending'",
            (order_id,),
        ).fetchone():
            return {"error": "A refund request for this order is already waiting for approval."}
        row = conn.execute(
            "INSERT INTO refund_requests (order_id, reason) VALUES (%s, %s) RETURNING id",
            (order_id, reason.strip()[:500] or "No reason given"),
        ).fetchone()
    return {"request_id": row["id"], "order_id": order_id, "item": order["item"], "status": "pending"}


def list_refunds() -> list[dict]:
    with pool.connection() as conn:
        return conn.execute(
            "SELECT r.id, r.order_id, r.reason, r.status, o.item, o.amount_paise, u.name AS customer "
            "FROM refund_requests r JOIN orders o ON o.id = r.order_id "
            "JOIN users u ON u.id = o.user_id "
            "ORDER BY (r.status = 'pending') DESC, r.id DESC LIMIT 100"
        ).fetchall()


def decide_refund(manager_id: int, request_id: int, approve: bool) -> dict:
    with pool.connection() as conn:
        # "AND status = 'pending'" means a double click cannot decide twice.
        row = conn.execute(
            "UPDATE refund_requests SET status = %s, decided_by = %s, decided_at = now() "
            "WHERE id = %s AND status = 'pending' RETURNING id, order_id, status",
            ("approved" if approve else "rejected", manager_id, request_id),
        ).fetchone()
        if not row:
            return {"error": "This request does not exist or is already decided."}
        if approve:
            # Same transaction: both updates happen, or neither does.
            conn.execute("UPDATE orders SET status = 'refunded' WHERE id = %s", (row["order_id"],))
    return row


def save_message(user_id: int, role: str, content: str) -> None:
    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO messages (user_id, role, content) VALUES (%s, %s, %s)",
            (user_id, role, content),
        )


def recent_messages(user_id: int, limit: int = 20) -> list[dict]:
    with pool.connection() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE user_id = %s ORDER BY id DESC LIMIT %s",
            (user_id, limit),
        ).fetchall()
    return rows[::-1]


def log_step(user_id: int, tool: str, tool_input: dict, output) -> None:
    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO agent_steps (user_id, tool, input, output) "
            "VALUES (%s, %s, %s::jsonb, %s::jsonb)",
            (user_id, tool, json.dumps(tool_input), json.dumps(output)),
        )


def list_steps() -> list[dict]:
    with pool.connection() as conn:
        return conn.execute(
            "SELECT s.created_at::timestamp(0)::text AS time, u.name AS customer, s.tool, "
            "s.input::text AS input, s.output::text AS output "
            "FROM agent_steps s JOIN users u ON u.id = s.user_id ORDER BY s.id DESC LIMIT 100"
        ).fetchall()
