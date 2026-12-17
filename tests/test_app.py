import pytest

from app import create_app


@pytest.fixture
def client():
    app = create_app("sqlite:///:memory:")
    return app.test_client()


def test_health(client):
    body = client.get("/health").get_json()
    assert body["status"] == "ok"


def test_menu_is_seeded(client):
    names = [m["name"] for m in client.get("/api/menu").get_json()]
    assert "Masala Chai" in names and len(names) == 5


def test_home_page(client):
    assert b"Chai Stall" in client.get("/").data


def test_place_and_update_order(client):
    resp = client.post("/api/orders", json={"customer": "Asha", "items": [
        {"menu_id": 1, "quantity": 2}, {"menu_id": 4, "quantity": 1}]})
    assert resp.status_code == 201
    order = resp.get_json()
    assert order["total"] == 2 * 20 + 15 and order["status"] == "received"
    updated = client.patch(f"/api/orders/{order['id']}", json={"status": "ready"}).get_json()
    assert updated["status"] == "ready"
    assert len(client.get("/api/orders").get_json()) == 1


def test_invalid_order_rejected(client):
    assert client.post("/api/orders", json={"customer": "Ravi", "items": []}).status_code == 400
    assert client.patch("/api/orders/99", json={"status": "ready"}).status_code == 404
