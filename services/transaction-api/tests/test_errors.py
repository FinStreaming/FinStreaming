from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from finstream_api.main import create_app
from finstream_api.security import Principal, require_permissions


class ValidationProbe(BaseModel):
    amount: int = Field(gt=0)


TransactionsReader = Annotated[Principal, Depends(require_permissions("transactions:read"))]


def validation_probe(payload: ValidationProbe) -> dict[str, int]:
    return {"amount": payload.amount}


def security_probe(principal: TransactionsReader) -> dict[str, str]:
    return {"subject": principal.subject}


def unexpected_error_probe() -> None:
    raise RuntimeError("private diagnostic details")


@pytest.fixture
def error_test_app() -> FastAPI:
    app = create_app()

    app.add_api_route(
        "/__test/validation",
        validation_probe,
        methods=["POST"],
    )
    app.add_api_route(
        "/__test/security",
        security_probe,
        methods=["GET"],
    )
    app.add_api_route(
        "/__test/unexpected",
        unexpected_error_probe,
        methods=["GET"],
    )
    return app


def assert_error_correlation_matches_header(response):
    response_id = response.headers["x-correlation-id"]
    error = response.json()["error"]
    assert error["correlation_id"] == response_id


def test_validation_error_uses_safe_envelope(error_test_app: FastAPI) -> None:
    with TestClient(error_test_app) as client:
        response = client.post(
            "/__test/validation",
            json={"amount": "SENSITIVE_TEST_MARKER"},
        )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "SENSITIVE_TEST_MARKER" not in response.text
    assert_error_correlation_matches_header(response)


def test_unconfigured_security_returns_safe_envelope(
    error_test_app: FastAPI,
) -> None:
    with TestClient(error_test_app, raise_server_exceptions=False) as client:
        response = client.get("/__test/security")

    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "SECURITY_NOT_CONFIGURED"
    assert error["message"] == "Security is not configured."
    assert_error_correlation_matches_header(response)


def test_unexpected_error_is_hidden_from_response(error_test_app: FastAPI) -> None:
    with TestClient(error_test_app, raise_server_exceptions=False) as client:
        response = client.get("/__test/unexpected")

    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "INTERNAL_SERVER_ERROR"
    assert "private diagnostic details" not in response.text
    assert_error_correlation_matches_header(response)
