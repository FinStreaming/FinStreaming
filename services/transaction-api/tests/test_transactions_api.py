from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from finstream_api.api.dependencies import get_transaction_service
from finstream_api.api.v1.transactions import (
    require_transaction_read,
    require_transaction_write,
)
from finstream_api.main import create_app
from finstream_api.schemas.transactions import (
    CreateTransactionRequest,
    TransactionResponse,
    TransactionStatus,
)
from finstream_api.security import Principal
from finstream_api.services.idempotency import calculate_request_fingerprint
from finstream_api.services.transactions import TransactionNotFoundError

VALID_REQUEST = {
    "amount_minor": 125000,
    "currency": "INR",
    "customer_ref": "CUST-00001",
    "merchant_ref": "MER-00001",
}
IDEMPOTENCY_KEY = "550e8400-e29b-41d4-a716-446655440000"
TRANSACTION_ID = UUID("b1e6f4a8-6f7a-4b2c-9a1d-123456789abc")
TEST_PRINCIPAL = Principal(
    subject="source-simulator",
    roles=frozenset({"simulator"}),
    permissions=frozenset({"transactions:read", "transactions:write"}),
)


def make_transaction_response() -> TransactionResponse:
    timestamp = datetime(2026, 12, 20, 0, 0, tzinfo=UTC)
    return TransactionResponse(
        transaction_id=TRANSACTION_ID,
        status=TransactionStatus.CREATED,
        amount_minor=125000,
        currency="INR",
        customer_ref="CUST-00001",
        merchant_ref="MER-00001",
        created_at=timestamp,
        updated_at=timestamp,
    )


class FakeTransactionService:
    def __init__(self) -> None:
        self.response = make_transaction_response()
        self.create_call: tuple[CreateTransactionRequest, str, UUID, str] | None = None
        self.requested_transaction_id: UUID | None = None
        self.get_error: Exception | None = None

    async def create_transaction(
        self,
        request: CreateTransactionRequest,
        *,
        principal_subject: str,
        idempotency_key: UUID,
        request_fingerprint: str,
    ) -> TransactionResponse:
        self.create_call = (
            request,
            principal_subject,
            idempotency_key,
            request_fingerprint,
        )
        return self.response

    async def get_transaction(
        self,
        transaction_id: UUID,
    ) -> TransactionResponse:
        self.requested_transaction_id = transaction_id
        if self.get_error is not None:
            raise self.get_error
        return self.response


@pytest.fixture
def configured_api():
    app = create_app()
    service = FakeTransactionService()
    app.dependency_overrides[get_transaction_service] = lambda: service
    app.dependency_overrides[require_transaction_write] = lambda: TEST_PRINCIPAL
    app.dependency_overrides[require_transaction_read] = lambda: TEST_PRINCIPAL

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, service

    app.dependency_overrides.clear()


def test_create_transaction_returns_resource_and_location(configured_api) -> None:
    client, service = configured_api

    response = client.post(
        "/api/v1/transactions",
        json=VALID_REQUEST,
        headers={"Idempotency-Key": IDEMPOTENCY_KEY},
    )

    assert response.status_code == 201
    assert response.headers["location"] == f"/api/v1/transactions/{TRANSACTION_ID}"
    assert response.headers["x-correlation-id"]
    body = response.json()
    assert body["transaction_id"] == str(TRANSACTION_ID)
    assert body["status"] == "CREATED"
    assert "correlation_id" not in body
    assert not {
        "event_id",
        "event_type",
        "event_sequence",
        "occurred_at",
        "schema_version",
        "source_system",
    }.intersection(body)

    assert service.create_call is not None
    request, principal_subject, idempotency_key, fingerprint = service.create_call
    assert request == CreateTransactionRequest.model_validate(VALID_REQUEST)
    assert principal_subject == TEST_PRINCIPAL.subject
    assert idempotency_key == UUID(IDEMPOTENCY_KEY)
    assert fingerprint == calculate_request_fingerprint(request)


@pytest.mark.parametrize(
    ("idempotency_key", "expected_code"),
    [
        (None, "IDEMPOTENCY_KEY_REQUIRED"),
        ("not-a-uuid", "INVALID_IDEMPOTENCY_KEY"),
    ],
)
def test_create_transaction_rejects_invalid_idempotency_key(
    configured_api,
    idempotency_key: str | None,
    expected_code: str,
) -> None:
    client, service = configured_api
    headers = {} if idempotency_key is None else {"Idempotency-Key": idempotency_key}

    response = client.post(
        "/api/v1/transactions",
        json=VALID_REQUEST,
        headers=headers,
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == expected_code
    assert response.json()["error"]["details"] == []
    assert response.json()["error"]["correlation_id"] == response.headers["x-correlation-id"]
    assert service.create_call is None
    if idempotency_key is not None:
        assert idempotency_key not in response.text


def test_create_transaction_rejects_invalid_body(configured_api) -> None:
    client, service = configured_api

    response = client.post(
        "/api/v1/transactions",
        json={**VALID_REQUEST, "amount_minor": 0},
        headers={"Idempotency-Key": IDEMPOTENCY_KEY},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert service.create_call is None


def test_get_transaction_returns_resource(configured_api) -> None:
    client, service = configured_api

    response = client.get(f"/api/v1/transactions/{TRANSACTION_ID}")

    assert response.status_code == 200
    assert response.json()["transaction_id"] == str(TRANSACTION_ID)
    assert service.requested_transaction_id == TRANSACTION_ID


def test_get_missing_transaction_returns_not_found(configured_api) -> None:
    client, service = configured_api
    service.get_error = TransactionNotFoundError()

    response = client.get(f"/api/v1/transactions/{TRANSACTION_ID}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TRANSACTION_NOT_FOUND"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/api/v1/transactions"),
        ("get", f"/api/v1/transactions/{TRANSACTION_ID}"),
    ],
)
def test_unconfigured_transaction_service_returns_503(method: str, path: str) -> None:
    app = create_app()
    app.dependency_overrides[require_transaction_write] = lambda: TEST_PRINCIPAL
    app.dependency_overrides[require_transaction_read] = lambda: TEST_PRINCIPAL

    with TestClient(app, raise_server_exceptions=False) as client:
        if method == "post":
            response = client.post(
                path,
                json=VALID_REQUEST,
                headers={"Idempotency-Key": IDEMPOTENCY_KEY},
            )
        else:
            response = client.get(path)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PERSISTENCE_NOT_CONFIGURED"
    app.dependency_overrides.clear()
