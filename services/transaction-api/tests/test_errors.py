from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from finstream_api.main import create_app
from finstream_api.security import Principal, require_permissions
from finstream_api.services.idempotency import parse_idempotency_key
from finstream_api.services.transactions import (
    IdempotencyKeyReusedError,
    IdempotencyRequestInProgressError,
    PersistenceNotConfiguredError,
    TransactionNotFoundError,
)


class ValidationProbe(BaseModel):
    amount: int = Field(gt=0)


TransactionsReader = Annotated[Principal, Depends(require_permissions("transactions:read"))]


def validation_probe(payload: ValidationProbe) -> dict[str, int]:
    return {"amount": payload.amount}


def security_probe(principal: TransactionsReader) -> dict[str, str]:
    return {"subject": principal.subject}


def unexpected_error_probe() -> None:
    raise RuntimeError("private diagnostic details")


def transaction_not_found_probe() -> None:
    raise TransactionNotFoundError


def persistence_not_configured_probe() -> None:
    raise PersistenceNotConfiguredError


def idempotency_key_reused_probe() -> None:
    raise IdempotencyKeyReusedError


def idempotency_request_in_progress_probe() -> None:
    raise IdempotencyRequestInProgressError


def idempotency_key_required_probe() -> None:
    parse_idempotency_key(None)


def invalid_idempotency_key_probe() -> None:
    parse_idempotency_key("SENSITIVE_INVALID_KEY")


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
    app.add_api_route(
        "/__test/transaction-not-found",
        transaction_not_found_probe,
        methods=["GET"],
    )
    app.add_api_route(
        "/__test/persistence-not-configured",
        persistence_not_configured_probe,
        methods=["GET"],
    )
    app.add_api_route(
        "/__test/idempotency-key-reused",
        idempotency_key_reused_probe,
        methods=["GET"],
    )
    app.add_api_route(
        "/__test/idempotency-request-in-progress",
        idempotency_request_in_progress_probe,
        methods=["GET"],
    )
    app.add_api_route(
        "/__test/idempotency-key-required",
        idempotency_key_required_probe,
        methods=["GET"],
    )
    app.add_api_route(
        "/__test/invalid-idempotency-key",
        invalid_idempotency_key_probe,
        methods=["GET"],
    )
    return app


def assert_error_correlation_matches_header(response):
    response_id = response.headers["x-correlation-id"]
    error = response.json()["error"]
    assert error["correlation_id"] == response_id
    assert error["details"] == []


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


def test_transaction_not_found_error_is_safe(error_test_app: FastAPI) -> None:
    with TestClient(error_test_app, raise_server_exceptions=False) as client:
        response = client.get("/__test/transaction-not-found")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "TRANSACTION_NOT_FOUND"
    assert error["message"] == "The requested transaction was not found."
    assert_error_correlation_matches_header(response)


def test_persistence_not_configured_error_is_safe(error_test_app: FastAPI) -> None:
    with TestClient(error_test_app, raise_server_exceptions=False) as client:
        response = client.get("/__test/persistence-not-configured")

    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "PERSISTENCE_NOT_CONFIGURED"
    assert error["message"] == "Transaction persistence is not configured."
    assert_error_correlation_matches_header(response)


@pytest.mark.parametrize(
    ("path", "error_code", "message"),
    [
        (
            "/__test/idempotency-key-reused",
            "IDEMPOTENCY_KEY_REUSED",
            "The Idempotency-Key was already used with a different request.",
        ),
        (
            "/__test/idempotency-request-in-progress",
            "IDEMPOTENCY_REQUEST_IN_PROGRESS",
            "A request with this Idempotency-Key is currently being processed.",
        ),
    ],
)
def test_idempotency_conflicts_are_safe(
    error_test_app: FastAPI,
    path: str,
    error_code: str,
    message: str,
) -> None:
    with TestClient(error_test_app, raise_server_exceptions=False) as client:
        response = client.get(path)

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == error_code
    assert error["message"] == message
    assert_error_correlation_matches_header(response)


@pytest.mark.parametrize(
    ("path", "error_code", "message"),
    [
        (
            "/__test/idempotency-key-required",
            "IDEMPOTENCY_KEY_REQUIRED",
            "The Idempotency-Key header is required for this request.",
        ),
        (
            "/__test/invalid-idempotency-key",
            "INVALID_IDEMPOTENCY_KEY",
            "The Idempotency-Key header must be a canonical UUID version 4.",
        ),
    ],
)
def test_idempotency_key_validation_errors_are_safe(
    error_test_app: FastAPI,
    path: str,
    error_code: str,
    message: str,
) -> None:
    with TestClient(error_test_app, raise_server_exceptions=False) as client:
        response = client.get(path)

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == error_code
    assert error["message"] == message
    assert "SENSITIVE_INVALID_KEY" not in response.text
    assert_error_correlation_matches_header(response)
