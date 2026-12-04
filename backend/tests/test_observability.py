import logging

from fastapi.testclient import TestClient

from app.main import create_app


def _client_with_boom() -> TestClient:
    app = create_app()

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("kaboom")

    return TestClient(app, raise_server_exceptions=False)


def test_successful_request_echoes_or_generates_request_id(client):
    echoed = client.get("/api/v1/health", headers={"X-Request-ID": "req-known"})
    assert echoed.headers["X-Request-ID"] == "req-known"

    generated = client.get("/api/v1/health")
    assert generated.headers["X-Request-ID"]
    assert generated.headers["X-Request-ID"] != "req-known"


def test_unhandled_error_is_logged_with_traceback_and_request_id(caplog):
    client = _client_with_boom()

    with caplog.at_level(logging.ERROR):
        response = client.get("/boom", headers={"X-Request-ID": "req-boom"})

    assert response.status_code == 500
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "internal_error"
    assert body["error"]["details"]["request_id"] == "req-boom"
    assert response.headers["X-Request-ID"] == "req-boom"

    record = next(r for r in caplog.records if r.name == "totalsell" and r.exc_info)
    assert record.exc_info is not None
    assert "kaboom" in str(record.exc_info[1])
    assert record.request_id == "req-boom"
