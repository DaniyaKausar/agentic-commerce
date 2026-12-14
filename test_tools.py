from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_search_respects_budget():
    r = client.get("/search", params={"query": "running shoes", "max_price": 4000})
    assert r.status_code == 200
    assert all(p["price"] <= 4000 for p in r.json())


def test_compare_returns_best():
    r = client.get("/compare", params={"ids": "1,2"})
    assert r.status_code == 200 and "best_rated" in r.json()


def test_add_to_cart_invalid_product():
    assert client.post("/cart/u1/add/9999").status_code == 404


def test_out_of_stock_rejected():
    assert client.post("/cart/u2/add/2").status_code == 400  # id 2 is out of stock


def test_cart_total_and_checkout():
    client.post("/cart/u3/add/1")
    client.post("/cart/u3/add/3")
    cart = client.get("/cart/u3").json()
    assert cart["total"] == sum(p["price"] for p in cart["items"])
    order = client.post("/checkout/u3").json()
    assert order["order_id"].startswith("ORD-")
    assert client.get("/cart/u3").json()["items"] == []


def test_checkout_empty_cart():
    assert client.post("/checkout/nobody").status_code == 400