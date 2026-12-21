"""Bearer-token authentication dependencies."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from finstream_api.security.contracts import (
    Principal,
    SecurityNotConfiguredError,
    UnauthenticatedError,
)
from finstream_api.security.token_verifier import (
    InvalidCredentialsError,
    TokenVerifier,
)

_bearer_scheme = HTTPBearer(auto_error=False)


def get_token_verifier(request: Request) -> TokenVerifier:
    """Get the configured verifier from the application."""
    verifier = getattr(request.app.state, "token_verifier", None)
    if verifier is None:
        raise SecurityNotConfiguredError
    return verifier


async def get_current_principal(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(_bearer_scheme),
    ],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
) -> Principal:
    """Authenticate the bearer token and return its principal."""
    if credentials is None or credentials.scheme.casefold() != "bearer":
        raise UnauthenticatedError

    try:
        return verifier.verify(credentials.credentials)
    except InvalidCredentialsError as exc:
        raise UnauthenticatedError from exc
