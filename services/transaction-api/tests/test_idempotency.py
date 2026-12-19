from uuid import UUID

import pytest

from finstream_api.schemas.transactions import CreateTransactionRequest
from finstream_api.services.idempotency import (
    IdempotencyKeyRequiredError,
    InvalidIdempotencyKeyError,
    calculate_request_fingerprint,
    parse_idempotency_key,
)

VALID_KEY = "550e8400-e29b-41d4-a716-446655440000"
VALID_COMMAND = {
    "amount_minor": 125000,
    "currency": "INR",
    "customer_ref": "CUST-00001",
    "merchant_ref": "MER-00001",
}


def test_parse_idempotency_key_returns_uuid_v4():
    parsed_key = parse_idempotency_key(VALID_KEY)

    assert parsed_key == UUID(VALID_KEY)
    assert parsed_key.version == 4


def test_parse_idempotency_key_normalizes_uppercase():
    uppercase_key = VALID_KEY.upper()

    parsed_key = parse_idempotency_key(uppercase_key)

    assert str(parsed_key) == VALID_KEY


def test_parse_idempotency_key_rejects_missing_value():
    with pytest.raises(IdempotencyKeyRequiredError):
        parse_idempotency_key(None)


@pytest.mark.parametrize(
    "value",
    [
        "",
        "not-a-uuid",
        "11111111-1111-1111-8111-111111111111",
        f"{{{VALID_KEY}}}",
        f"urn:uuid:{VALID_KEY}",
        VALID_KEY.replace("-", ""),
        f" {VALID_KEY}",
        f"{VALID_KEY} ",
    ],
)
def test_parse_idempotency_key_rejects_noncanonical_values(value):
    with pytest.raises(InvalidIdempotencyKeyError):
        parse_idempotency_key(value)


def test_request_fingerprint_matches_canonical_v1_digest():
    command = CreateTransactionRequest.model_validate(VALID_COMMAND)

    assert (
        calculate_request_fingerprint(command)
        == "f06136f0862a62660d05f7a6cb3739bd339052ffe7876ed7c37f144711c4fe72"
    )


def test_request_fingerprint_is_independent_of_input_key_order():
    command_in_reverse_order = CreateTransactionRequest.model_validate(
        dict(reversed(list(VALID_COMMAND.items())))
    )

    assert calculate_request_fingerprint(
        CreateTransactionRequest.model_validate(VALID_COMMAND)
    ) == calculate_request_fingerprint(command_in_reverse_order)


def test_request_fingerprint_changes_when_command_changes():
    original = CreateTransactionRequest.model_validate(VALID_COMMAND)
    changed = CreateTransactionRequest.model_validate({**VALID_COMMAND, "amount_minor": 125001})

    assert calculate_request_fingerprint(original) != calculate_request_fingerprint(changed)
