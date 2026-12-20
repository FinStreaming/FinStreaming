import hashlib
import json
from uuid import UUID

from finstream_api.schemas.transactions import CreateTransactionRequest


class IdempotencyKeyRequiredError(ValueError):
    """Raised when an idempotency key was not supplied."""

    error_code = "IDEMPOTENCY_KEY_REQUIRED"
    safe_message = "The Idempotency-Key header is required for this request."


class InvalidIdempotencyKeyError(ValueError):
    """Raised when the idempotency key is not a canonical UUID version 4."""

    error_code = "INVALID_IDEMPOTENCY_KEY"
    safe_message = "The Idempotency-Key header must be a canonical UUID version 4."


def parse_idempotency_key(value: str | None) -> UUID:
    """Parse the idempotency key from the request header.

    Args:
        value: The value of the Idempotency-Key header.

    Returns:
        The parsed idempotency key as a UUID.

    Raises:
        IdempotencyKeyRequiredError: If the value is None.
        InvalidIdempotencyKeyError: If the value is not a valid UUID version 4.
    """
    if value is None:
        raise IdempotencyKeyRequiredError

    normalized_value = value.lower()

    try:
        parsed_value = UUID(normalized_value)
    except ValueError as exc:
        raise InvalidIdempotencyKeyError from exc

    if parsed_value.version != 4 or str(parsed_value) != normalized_value:
        raise InvalidIdempotencyKeyError

    return parsed_value


def calculate_request_fingerprint(command: CreateTransactionRequest) -> str:
    """Hash the validated command using the approved v1 canonical JSON format."""
    normalized_command = command.model_dump(
        mode="json",
        by_alias=True,
        exclude_unset=False,
        exclude_defaults=False,
        exclude_none=False,
    )
    canonical_json = json.dumps(
        normalized_command,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()
