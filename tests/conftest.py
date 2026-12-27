import uuid

import pytest

from app.db import create_tables, pool


@pytest.fixture(scope="session", autouse=True)
def database():
    pool.open()
    create_tables()
    yield
    pool.close()


@pytest.fixture
def make_user():
    def _make(role="customer"):
        with pool.connection() as conn:
            return conn.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES ('Test', %s, 'x:x', %s) RETURNING id",
                (f"{uuid.uuid4().hex}@test.local", role),
            ).fetchone()["id"]
    return _make


@pytest.fixture
def make_order():
    def _make(user_id, status="delivered", delivered_days_ago=1):
        with pool.connection() as conn:
            return conn.execute(
                "INSERT INTO orders (user_id, item, amount_paise, status, delivered_at) "
                "VALUES (%s, 'Lamp', 50000, %s, now() - %s * interval '1 day') RETURNING id",
                (user_id, status, delivered_days_ago),
            ).fetchone()["id"]
    return _make
