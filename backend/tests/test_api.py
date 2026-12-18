from fastapi.testclient import TestClient

from app.main import app


def test_root_and_health():
    with TestClient(app) as client:
        assert client.get("/").json()["name"] == "Rootly"
        assert client.get("/health").status_code == 200
