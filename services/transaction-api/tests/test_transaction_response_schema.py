from datetime import datetime, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from finstream_api.schemas.transactions import TransactionResponse, TransactionStatus

VALID_RESPONSE = {
    "transaction_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "CREATED",
    "amount_minor": 125000,
    "currency": "INR",
    "customer_ref": "CUST-00001",
    "merchant_ref": "MER-00001",
    "created_at": "2026-12-16T10:30:00Z",
    "updated_at": "2026-12-16T10:30:00Z",
}

APPROVED_STATUSES = {
    "CREATED",
    "PENDING",
    "CANCELLED",
    "AUTHORIZED",
    "DECLINED",
    "FAILED",
    "EXPIRED",
    "CAPTURED",
    "VOIDED",
    "SETTLEMENT_PENDING",
    "REFUND_PENDING",
    "SETTLED",
    "SETTLEMENT_FAILED",
    "PARTIALLY_REFUNDED",
    "REFUNDED",
    "CHARGEBACK_OPEN",
}


def test_accepts_valid_transaction_response():
    response = TransactionResponse.model_validate(VALID_RESPONSE)

    assert response.transaction_id == UUID(VALID_RESPONSE["transaction_id"])
    assert response.status == TransactionStatus.CREATED
    assert response.amount_minor == 125000


def test_transaction_status_enum_matches_approved_statuses():
    assert {status.value for status in TransactionStatus} == APPROVED_STATUSES


@pytest.mark.parametrize("status", sorted(APPROVED_STATUSES))
def test_accepts_each_approved_status(status):
    response_data = {**VALID_RESPONSE, "status": status}
    response = TransactionResponse.model_validate(response_data)

    assert response.status.value == status


def test_rejects_unknown_status():
    with pytest.raises(ValidationError):
        TransactionResponse.model_validate({**VALID_RESPONSE, "status": "UNKNOWN"})


@pytest.mark.parametrize(
    ("field", "timestamp"),
    [
        ("created_at", "2026-12-16T10:30:00"),
        ("updated_at", "2026-12-16T10:30:00"),
        ("created_at", "2026-12-16T15:30:00+05:00"),
        ("updated_at", "2026-12-16T15:30:00+05:00"),
    ],
)
def test_rejects_naive_or_non_utc_timestamps(field, timestamp):
    with pytest.raises(ValidationError):
        TransactionResponse.model_validate({**VALID_RESPONSE, field: timestamp})


@pytest.mark.parametrize(
    "extra_field",
    [
        "event_id",
        "event_type",
        "event_sequence",
        "occurred_at",
        "schema_version",
        "source_system",
        "correlation_id",
    ],
)
def test_rejects_event_and_correlation_fields(extra_field):
    with pytest.raises(ValidationError):
        TransactionResponse.model_validate(
            {**VALID_RESPONSE, extra_field: "not part of the transaction resource"}
        )


def test_serializes_only_transaction_resource_fields():
    response = TransactionResponse.model_validate(VALID_RESPONSE)
    serialized = response.model_dump(mode="json")

    expected_fields = {
        "transaction_id",
        "status",
        "amount_minor",
        "currency",
        "customer_ref",
        "merchant_ref",
        "created_at",
        "updated_at",
    }

    assert set(serialized) == expected_fields
    assert serialized["transaction_id"] == VALID_RESPONSE["transaction_id"]

    for field in ("created_at", "updated_at"):
        timestamp = datetime.fromisoformat(serialized[field].replace("Z", "+00:00"))
        assert timestamp.utcoffset() == timedelta(0)
