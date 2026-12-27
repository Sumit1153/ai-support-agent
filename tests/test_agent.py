import pytest

from app import agent, services


@pytest.fixture(autouse=True)
def use_demo_model(monkeypatch):
    monkeypatch.setattr(agent, "MODEL", "demo")


def test_refund_chat_creates_request_and_log(make_user, make_order):
    user = make_user()
    order = make_order(user)
    answer = agent.chat(user, f"refund order {order}, it is damaged")
    assert "manager will review" in answer
    assert services.get_order(user, order)["refund_status"] == "pending"
    assert any(f'"order_id": {order}' in s["input"] for s in services.list_steps())
    assert [m["role"] for m in services.recent_messages(user)] == ["user", "assistant"]


def test_chat_cannot_read_other_customers_order(make_user, make_order):
    order = make_order(make_user())
    assert "no order number" in agent.chat(make_user(), f"where is order {order}")
