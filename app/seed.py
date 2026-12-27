"""Demo data, added only once."""
from .auth import hash_password
from .db import pool

USERS = [
    ("Asha", "asha@example.com", "customer"),
    ("Ravi", "ravi@example.com", "customer"),
    ("Meera (manager)", "manager@example.com", "manager"),
]
# owner, item, paise, status, days since order, days since delivery
ORDERS = [
    ("asha@example.com", "Wireless earbuds", 249900, "delivered", 6, 2),
    ("asha@example.com", "Laptop stand", 129900, "shipped", 3, None),
    ("asha@example.com", "Office chair", 899900, "delivered", 40, 33),
    ("ravi@example.com", "Mechanical keyboard", 459900, "delivered", 5, 1),
    ("ravi@example.com", "USB-C cable", 39900, "placed", 1, None),
]


def seed_once() -> None:
    with pool.connection() as conn:
        if conn.execute("SELECT 1 AS x FROM users WHERE email = 'asha@example.com'").fetchone():
            return
        ids = {}
        for name, email, role in USERS:
            ids[email] = conn.execute(
                "INSERT INTO users (name, email, password_hash, role) "
                "VALUES (%s, %s, %s, %s) RETURNING id",
                (name, email, hash_password("demo1234"), role),
            ).fetchone()["id"]
        for email, item, paise, status, ordered, delivered in ORDERS:
            conn.execute(
                "INSERT INTO orders (user_id, item, amount_paise, status, ordered_at, delivered_at) "
                "VALUES (%s, %s, %s, %s, now() - %s * interval '1 day', now() - %s * interval '1 day')",
                (ids[email], item, paise, status, ordered, delivered),
            )
