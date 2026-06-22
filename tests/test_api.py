from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_check() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_summary_returns_quality_metrics() -> None:
    response = client.get("/api/summary")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1248
    assert data["passed"] == 1173
    assert data["failed"] == 41
    assert data["stability"] == 94.1


def test_report_contains_failed_and_flaky_tests() -> None:
    response = client.get("/api/report")

    assert response.status_code == 200
    data = response.json()
    assert data["run_id"] == "TR-4821"
    assert len(data["failed_tests"]) > 0
    assert len(data["flaky_tests"]) > 0

