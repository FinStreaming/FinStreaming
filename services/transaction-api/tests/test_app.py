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
    paths = openapi["paths"]
    post_transaction = paths["/api/v1/transactions"]["post"]
    get_transaction = paths["/api/v1/transactions/{transaction_id}"]["get"]
    assert "201" in post_transaction["responses"]
    assert "400" in post_transaction["responses"]
    assert "503" in post_transaction["responses"]
    assert "200" in get_transaction["responses"]
    assert "404" in get_transaction["responses"]
    assert "503" in get_transaction["responses"]
    request_schema = post_transaction["requestBody"]["content"]["application/json"]["schema"]
    assert request_schema["$ref"].endswith("/CreateTransactionRequest")
    idempotency_parameter = next(
        parameter
        for parameter in post_transaction["parameters"]
        if parameter["name"] == "Idempotency-Key"
    )
    assert idempotency_parameter["in"] == "header"
    assert idempotency_parameter["required"] is True
    response_schema = post_transaction["responses"]["201"]["content"]["application/json"]["schema"]
    assert response_schema["$ref"].endswith("/TransactionResponse")


# The import brings in FastAPI's app type and test client, your settings class, and te factory
# The first test passes custom settings and checks that the factory uses them.
# The second test uses TestClient as a context manager, excercising the currently empty lifespan hook on startup and shutdown, and checks that the OpenAPI schema is available and correct.
# The /openapi.json request checks that OpenAPI is available anr reports the expected metadata.
