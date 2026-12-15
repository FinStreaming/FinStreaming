from fastapi import FastAPI
from fastapi.testclient import TestClient

from finstream_api.core.config import Settings
from finstream_api.main import create_app


def test_create_app_uses_injected_settings():
    # Create a custom Settings object for testing
    test_settings = Settings(app_name="Finstream Test API")

    # Create the FastAPI application using the custom settings
    app = create_app(settings=test_settings)

    assert isinstance(app, FastAPI)
    assert app.title == "Finstream Test API"


def test_openapi_is_available_and_lifespan_runs():
    app = create_app(Settings(app_name="Finstream Test API"))

    # Entering and leaving this context starts and shut down the app.
    with TestClient(app) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    openapi = response.json()
    assert openapi["info"]["title"] == "Finstream Test API"
    assert openapi["info"]["version"] == "0.1.0"


# The import brings in FastAPI's app type and test client, your settings class, and te factory
# The first test passes custom settings and checks that the factory uses them.
# The second test uses TestClient as a context manager, excercising the currently empty lifespan hook on startup and shutdown, and checks that the OpenAPI schema is available and correct.
# The /openapi.json request checks that OpenAPI is available anr reports the expected metadata.
