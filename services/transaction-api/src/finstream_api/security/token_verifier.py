"""JWT bearer-token verification for the non-production API profile."""

from collections.abc import Mapping
from math import isfinite

import jwt
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

from finstream_api.core.config import Settings
from finstream_api.security.contracts import Principal, SecurityNotConfiguredError
from finstream_api.security.policies import (
    UnknownRoleError,
    permissions_for_roles,
)

_ISSUER = "finstream-dev"
_AUDIENCE = "finstream-transaction-api"
_ALGORITHM = "RS256"
_CLOCK_SKEW_SECONDS = 60
_MAX_TOKEN_LIFETIME_SECONDS = 15 * 60
_REQUIRED_CLAIMS = ("iss", "aud", "sub", "iat", "nbf", "exp", "jti", "roles")


class InvalidCredentialsError(Exception):
    """Raised when a bearer token is invalid or cannot be verified."""


class TokenVerifier:
    """Verify bearer tokens and return server-authorized principals."""

    def __init__(
        self,
        public_keys: Mapping[str, RSAPublicKey],
        *,
        environment: str,
    ) -> None:
        if environment.strip().casefold() in {"prod", "production"}:
            raise SecurityNotConfiguredError

        if not public_keys:
            raise SecurityNotConfiguredError

        for key_id, public_key in public_keys.items():
            if not key_id or not isinstance(public_key, RSAPublicKey) or public_key.key_size < 2048:
                raise SecurityNotConfiguredError

        self.__public_keys = dict(public_keys)
        self.__environment = environment

    @classmethod
    def from_settings(cls, settings: Settings) -> "TokenVerifier":
        """Load public verification keys from the configured directory."""
        key_directory = settings.auth_public_keys_dir

        if key_directory is None or not key_directory.is_dir():
            raise SecurityNotConfiguredError

        public_keys: dict[str, RSAPublicKey] = {}

        for key_path in sorted(key_directory.glob("*.pem")):
            try:
                public_key = serialization.load_pem_public_key(key_path.read_bytes())
            except (OSError, TypeError, ValueError, UnsupportedAlgorithm) as exc:
                raise SecurityNotConfiguredError from exc

            if not isinstance(public_key, RSAPublicKey) or public_key.key_size < 2048:
                raise SecurityNotConfiguredError

            public_keys[key_path.stem] = public_key

        if not public_keys:
            raise SecurityNotConfiguredError

        return cls(public_keys, environment=settings.environment)

    def verify(self, token: str) -> Principal:
        """Validate a JWT and return its identity with server-derived permissions."""
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise InvalidCredentialsError from exc

        key_id = header.get("kid")
        if header.get("alg") != _ALGORITHM or not isinstance(key_id, str) or not key_id:
            raise InvalidCredentialsError

        public_key = self.__public_keys.get(key_id)
        if public_key is None:
            raise InvalidCredentialsError

        try:
            claims = jwt.decode(
                token,
                public_key,
                algorithms=[_ALGORITHM],
                issuer=_ISSUER,
                audience=_AUDIENCE,
                leeway=_CLOCK_SKEW_SECONDS,
                options={"require": _REQUIRED_CLAIMS},
            )
        except jwt.PyJWTError as exc:
            raise InvalidCredentialsError from exc

        subject = claims.get("sub")
        token_id = claims.get("jti")
        roles = claims.get("roles")

        if not isinstance(subject, str) or not subject.strip():
            raise InvalidCredentialsError

        if not isinstance(token_id, str) or not token_id.strip():
            raise InvalidCredentialsError
        if (
            not isinstance(roles, list)
            or not roles
            or any(not isinstance(role, str) or not role.strip() for role in roles)
        ):
            raise InvalidCredentialsError

        issued_at = claims.get("iat")
        expires_at = claims.get("exp")
        not_before = claims.get("nbf")

        for time_claim in (issued_at, expires_at, not_before):
            if (
                isinstance(time_claim, bool)
                or not isinstance(time_claim, (int, float))
                or not isfinite(time_claim)
            ):
                raise InvalidCredentialsError

        if expires_at <= issued_at:
            raise InvalidCredentialsError
        if expires_at - issued_at > _MAX_TOKEN_LIFETIME_SECONDS:
            raise InvalidCredentialsError

        try:
            permissions = permissions_for_roles(
                roles,
                environment=self.__environment,
            )
        except UnknownRoleError as exc:
            raise InvalidCredentialsError from exc

        return Principal(
            subject=subject,
            roles=frozenset(roles),
            permissions=permissions,
        )
