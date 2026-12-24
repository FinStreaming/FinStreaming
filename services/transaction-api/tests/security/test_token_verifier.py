from time import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from finstream_api.core.config import Settings
from finstream_api.security.contracts import SecurityNotConfiguredError
from finstream_api.security.policies import TRANSACTIONS_READ, TRANSACTIONS_WRITE
from finstream_api.security.token_verifier import (
    InvalidCredentialsError,
    TokenVerifier,
)


@pytest.fixture(scope="module")
def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def other_signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def verifier(signing_key):
    return TokenVerifier(
        {"test-key": signing_key.public_key()},
        environment="test",
    )


def _default_claims(**overrides):
    now = int(time())
    claims = {
        "iss": "finstream-dev",
        "aud": "finstream-transaction-api",
        "sub": "test-subject",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": "test-token-id",
        "roles": ["Administrator"],
    }
    claims.update(overrides)
    return claims


def _encode_token(
    private_key,
    *,
    claims=None,
    kid="test-key",
    algorithm="RS256",
):
    token_headers = {} if kid is None else {"kid": kid}
    return jwt.encode(
        _default_claims() if claims is None else claims,
        private_key,
        algorithm=algorithm,
        headers=token_headers,
    )


def test_valid_administrator_token_returns_principal(signing_key, verifier):
    token = _encode_token(signing_key)

    principal = verifier.verify(token)

    assert principal.subject == "test-subject"
    assert principal.roles == frozenset({"Administrator"})
    assert principal.permissions == frozenset({TRANSACTIONS_READ, TRANSACTIONS_WRITE})


def test_token_permissions_claim_does_not_override_role_policy(signing_key, verifier):
    token = _encode_token(
        signing_key,
        claims=_default_claims(
            roles=["Read-only Viewer"],
            permissions=[TRANSACTIONS_WRITE],
        ),
    )

    principal = verifier.verify(token)

    assert principal.permissions == frozenset({TRANSACTIONS_READ})


def test_invalid_signature_is_rejected(other_signing_key, verifier):
    token = _encode_token(other_signing_key)

    with pytest.raises(InvalidCredentialsError):
        verifier.verify(token)


def test_malformed_token_is_rejected(verifier):
    with pytest.raises(InvalidCredentialsError):
        verifier.verify("not.a.jwt")


@pytest.mark.parametrize("kid", [None, "unknown-key"])
def test_missing_or_unknown_kid_is_rejected(signing_key, verifier, kid):
    token = _encode_token(signing_key, kid=kid)

    with pytest.raises(InvalidCredentialsError):
        verifier.verify(token)


@pytest.mark.parametrize(
    "claim_overrides",
    [
        {"iss": "wrong-issuer"},
        {"aud": "wrong-audience"},
    ],
)
def test_wrong_issuer_or_audience_is_rejected(signing_key, verifier, claim_overrides):
    token = _encode_token(
        signing_key,
        claims=_default_claims(**claim_overrides),
    )

    with pytest.raises(InvalidCredentialsError):
        verifier.verify(token)


@pytest.mark.parametrize(
    "claim_overrides",
    [
        {"exp": int(time()) - 120},
        {"nbf": int(time()) + 120},
    ],
)
def test_expired_or_not_yet_valid_token_is_rejected(
    signing_key,
    verifier,
    claim_overrides,
):
    token = _encode_token(
        signing_key,
        claims=_default_claims(**claim_overrides),
    )

    with pytest.raises(InvalidCredentialsError):
        verifier.verify(token)


def test_token_lifetime_over_fifteen_minutes_is_rejected(signing_key, verifier):
    now = int(time())
    token = _encode_token(
        signing_key,
        claims=_default_claims(iat=now, nbf=now, exp=now + 901),
    )

    with pytest.raises(InvalidCredentialsError):
        verifier.verify(token)


@pytest.mark.parametrize(
    "required_claim",
    ["iss", "aud", "sub", "iat", "nbf", "exp", "jti", "roles"],
)
def test_missing_required_claim_is_rejected(signing_key, verifier, required_claim):
    claims = _default_claims()
    claims.pop(required_claim)
    token = _encode_token(signing_key, claims=claims)

    with pytest.raises(InvalidCredentialsError):
        verifier.verify(token)


@pytest.mark.parametrize(
    "roles",
    [
        "Administrator",
        [],
        ["Unrecognized Role"],
        ["Administrator", ""],
    ],
)
def test_invalid_roles_are_rejected(signing_key, verifier, roles):
    token = _encode_token(
        signing_key,
        claims=_default_claims(roles=roles),
    )

    with pytest.raises(InvalidCredentialsError):
        verifier.verify(token)


def test_unsupported_algorithm_is_rejected(signing_key, verifier):
    token = jwt.encode(
        _default_claims(),
        "unit-test-only-signing-value-with-at-least-32-bytes",
        algorithm="HS256",
        headers={"kid": "test-key"},
    )

    with pytest.raises(InvalidCredentialsError):
        verifier.verify(token)


def test_missing_key_directory_is_security_not_configured(monkeypatch):
    monkeypatch.delenv("FINSTREAM_AUTH_PUBLIC_KEYS_DIR", raising=False)
    settings = Settings(auth_public_keys_dir=None, environment="test")

    with pytest.raises(SecurityNotConfiguredError):
        TokenVerifier.from_settings(settings)


def test_invalid_pem_file_is_security_not_configured(tmp_path):
    (tmp_path / "test-key.pem").write_text("not a public key", encoding="ascii")
    settings = Settings(auth_public_keys_dir=tmp_path, environment="test")

    with pytest.raises(SecurityNotConfiguredError):
        TokenVerifier.from_settings(settings)


def test_empty_public_key_directory_is_security_not_configured(tmp_path):
    settings = Settings(auth_public_keys_dir=tmp_path, environment="test")

    with pytest.raises(SecurityNotConfiguredError):
        TokenVerifier.from_settings(settings)


def test_from_settings_loads_public_pem_key(tmp_path, signing_key):
    public_key_pem = signing_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    (tmp_path / "test-key.pem").write_bytes(public_key_pem)
    settings = Settings(auth_public_keys_dir=tmp_path, environment="test")
    token_verifier = TokenVerifier.from_settings(settings)
    token = _encode_token(signing_key)

    principal = token_verifier.verify(token)

    assert principal.subject == "test-subject"


def test_rsa_key_smaller_than_2048_bits_is_rejected():
    small_key = rsa.generate_private_key(public_exponent=65537, key_size=1024)

    with pytest.raises(SecurityNotConfiguredError):
        TokenVerifier(
            {"small-key": small_key.public_key()},
            environment="test",
        )


def test_development_verifier_is_disabled_in_production(signing_key):
    with pytest.raises(SecurityNotConfiguredError):
        TokenVerifier(
            {"test-key": signing_key.public_key()},
            environment="production",
        )
