from concurrent.futures import ThreadPoolExecutor

from app import services


def test_refund_waits_for_manager(make_user, make_order):
    user, manager = make_user(), make_user("manager")
    order = make_order(user)
    request = services.request_refund(user, order, "broken")
    assert request["status"] == "pending"
    assert services.get_order(user, order)["status"] == "delivered"  # nothing refunded yet
    services.decide_refund(manager, request["request_id"], True)
    assert services.get_order(user, order)["status"] == "refunded"
    assert "already decided" in services.decide_refund(manager, request["request_id"], False)["error"]


def test_customer_cannot_touch_other_orders(make_user, make_order):
    order = make_order(make_user())
    stranger = make_user()
    assert "error" in services.get_order(stranger, order)
    assert "error" in services.request_refund(stranger, order, "mine now")


def test_refund_rules(make_user, make_order):
    user = make_user()
    assert "period is over" in services.request_refund(user, make_order(user, delivered_days_ago=8), "x")["error"]
    shipped = make_order(user, status="shipped", delivered_days_ago=None)
    assert "Only delivered" in services.request_refund(user, shipped, "x")["error"]


def test_can_ask_again_after_rejection(make_user, make_order):
    user, order_owner_manager = make_user(), make_user("manager")
    order = make_order(user)
    first = services.request_refund(user, order, "x")
    services.decide_refund(order_owner_manager, first["request_id"], False)
    assert services.request_refund(user, order, "photos attached")["status"] == "pending"


def test_ten_requests_at_once_create_one(make_user, make_order):
    user = make_user()
    order = make_order(user)
    with ThreadPoolExecutor(10) as threads:
        results = list(threads.map(lambda _: services.request_refund(user, order, "x"), range(10)))
    assert sum("request_id" in r for r in results) == 1
