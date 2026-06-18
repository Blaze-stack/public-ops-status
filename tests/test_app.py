from fastapi.testclient import TestClient

from app.config import AppConfig, MonitorConfig
from app.main import app


def test_health():
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_index_renders():
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert "Public Ops Status" in response.text


def test_status_with_no_monitors(monkeypatch):
    client = TestClient(app)

    def fake_config():
        return AppConfig(monitors=[])

    app.dependency_overrides.clear()
    monkeypatch.setattr("app.main.get_config", fake_config)

    response = client.get("/api/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert payload["monitors"] == []


def test_status_with_config_error(monkeypatch):
    client = TestClient(app)

    def broken_config():
        raise ValueError("broken config")

    monkeypatch.setattr("app.main.get_config", broken_config)

    response = client.get("/api/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is False
    assert payload["config_error"] == "broken config"
