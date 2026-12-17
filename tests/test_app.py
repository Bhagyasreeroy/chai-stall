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
