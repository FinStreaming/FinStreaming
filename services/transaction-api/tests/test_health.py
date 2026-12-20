from fastapi.testclient import TestClient

from finstream_api.main import create_app


def test_health_endpoints():
    app = create_app()

    with TestClient(app) as client:
        response = client.get("/health/live")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

        response = client.get("/health/ready")
        assert response.status_code == 200
        assert response.json() == {"status": "ready"}
