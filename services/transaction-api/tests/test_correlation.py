from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from finstream_api.main import create_app


def test_missing_correlation_id_is_generated():
    with TestClient(create_app()) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    correlation_id = response.headers["x-correlation-id"]
    parsed_id = UUID(correlation_id)

    assert parsed_id.version == 4  # Check if it's a valid UUIDv4
    assert str(parsed_id) == correlation_id  # Ensure the string representation matches the header


def test_uppercase_correlation_id_is_normalized():
    supplied_id = "ABCDEF12-3456-4ABC-8DEF-1234567890AB"

    with TestClient(create_app()) as client:
        response = client.get("/health/live", headers={"X-Correlation-ID": supplied_id})

    assert response.status_code == 200
    assert (
        response.headers["x-correlation-id"] == supplied_id.lower()
    )  # Ensure the header is normalized to lowercase


@pytest.mark.parametrize(
    "invalid_id",
    [
        "",
        "not-a-uuid",
        "12345",
        "g1234567-89ab-cdef-0123-456789abcdef",  # Invalid hex character
        "12345678-1234-1234-1234-1234567890",  # Too short
        "12345678-1234-1234-1234-1234567890abcdef",  # Too long
        "11111111-1111-1111-8111-111111111111",
        "{abcdef12-3456-4abc-8def-1234567890ab}",
        "urn:uuid:abcdef12-3456-4abc-8def-1234567890ab",
        "abcdef1234564abc8def1234567890ab",
        " abcdef12-3456-4abc-8def-1234567890ab",
        "abcdef12-3456-4abc-8def-1234567890ab ",
    ],
)
def test_invalid_correlation_id_returns_safe_error(invalid_id):
    with TestClient(create_app()) as client:
        response = client.get("/health/live", headers={"X-Correlation-ID": invalid_id})

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "INVALID_CORRELATION_ID"

    response_id = response.headers["x-correlation-id"]
    assert error["correlation_id"] == response_id
    assert UUID(response_id).version == 4  # Ensure the returned correlation ID is a valid UUIDv4
    if invalid_id:
        assert invalid_id not in response.text
