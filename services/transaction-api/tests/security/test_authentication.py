from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from finstream_api.core.config import Settings
from finstream_api.main import create_app
from finstream_api.security.authentication import get_token_verifier
from finstream_api.security.contracts import Principal
from finstream_api.security.dependencies import require_permissions
from finstream_api.security.policies import TRANSACTIONS_READ, TRANSACTIONS_WRITE
from finstream_api.security.token_verifier import InvalidCredentialsError


class FakeTokenVerifier:
    def verify(self, token: str) -> Principal:
        if token == "valid-reader":
            return Principal(
                subject="reader-1",
                roles=frozenset({"Read-only Viewer"}),
                permissions=frozenset({TRANSACTIONS_READ}),
            )
        if token == "valid-writer":
            return Principal(
                subject="writer-1",
                roles=frozenset({"Administrator"}),
                permissions=frozenset({TRANSACTIONS_READ, TRANSACTIONS_WRITE}),
            )
        raise InvalidCredentialsError("private verifier diagnostic")


ReadPrincipal = Annotated[
    Principal,
    Depends(require_permissions(TRANSACTIONS_READ)),
]
WritePrincipal = Annotated[
    Principal,
    Depends(require_permissions(TRANSACTIONS_WRITE)),
]


def read_probe(principal: ReadPrincipal) -> dict[str, str]:
    return {"subject": principal.subject}


def write_probe(principal: WritePrincipal) -> dict[str, str]:
    return {"subject": principal.subject}


@pytest.fixture
def auth_test_app() -> FastAPI:
    app = create_app(Settings(environment="test"))
    app.add_api_route("/__test/read", read_probe, methods=["GET"])
    app.add_api_route("/__test/write", write_probe, methods=["GET"])
    app.dependency_overrides[get_token_verifier] = FakeTokenVerifier
    return app


def assert_security_error_envelope(response, *, error_code: str) -> None:
    error = response.json()["error"]
    assert error["code"] == error_code
    assert error["details"] == []
    assert error["correlation_id"] == response.headers["x-correlation-id"]


def test_missing_bearer_token_returns_401(auth_test_app: FastAPI) -> None:
    with TestClient(auth_test_app) as client:
        response = client.get("/__test/read")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert_security_error_envelope(response, error_code="UNAUTHENTICATED")


def test_invalid_bearer_token_returns_safe_401(
    auth_test_app: FastAPI,
    caplog: pytest.LogCaptureFixture,
) -> None:
    token = "invalid-test-token"
    with TestClient(auth_test_app) as client:
        response = client.get(
            "/__test/read",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 401
    assert token not in response.text
    assert "private verifier diagnostic" not in response.text
    assert token not in caplog.text
    assert "private verifier diagnostic" not in caplog.text
    assert_security_error_envelope(response, error_code="UNAUTHENTICATED")


def test_authenticated_user_without_permission_returns_403(
    auth_test_app: FastAPI,
) -> None:
    with TestClient(auth_test_app) as client:
        response = client.get(
            "/__test/write",
            headers={"Authorization": "Bearer valid-reader"},
        )

    assert response.status_code == 403
    assert_security_error_envelope(response, error_code="FORBIDDEN")


def test_valid_permissions_allow_protected_request(auth_test_app: FastAPI) -> None:
    with TestClient(auth_test_app) as client:
        response = client.get(
            "/__test/write",
            headers={"Authorization": "Bearer valid-writer"},
        )

    assert response.status_code == 200
    assert response.json() == {"subject": "writer-1"}


def test_unconfigured_verifier_fails_closed() -> None:
    app = create_app(Settings(environment="test"))
    app.add_api_route("/__test/read", read_probe, methods=["GET"])

    with TestClient(app) as client:
        response = client.get(
            "/__test/read",
            headers={"Authorization": "Bearer valid-reader"},
        )

    assert response.status_code == 503
    assert_security_error_envelope(response, error_code="SECURITY_NOT_CONFIGURED")


def test_health_endpoint_is_public() -> None:
    app = create_app(Settings(environment="test"))

    with TestClient(app) as client:
        response = client.get("/health/live")

    assert response.status_code == 200


def test_openapi_declares_bearer_auth_only_for_protected_routes(
    auth_test_app: FastAPI,
) -> None:
    with TestClient(auth_test_app) as client:
        openapi = client.get("/openapi.json").json()

    read_operation = openapi["paths"]["/__test/read"]["get"]
    health_operation = openapi["paths"]["/health/live"]["get"]

    assert any("HTTPBearer" in requirement for requirement in read_operation["security"])
    assert "security" not in health_operation
