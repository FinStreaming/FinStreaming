import asyncio

import pytest

from finstream_api.security import (
    Principal,
    SecurityNotConfiguredError,
    require_permissions,
)


def test_principal_has_immutable_authorization_attributes() -> None:
    principal = Principal(
        subject="user-123",
        roles={"Risk Analyst"},
        permissions={"transactions:read"},
    )

    assert principal.roles == frozenset({"Risk Analyst"})
    assert principal.permissions == frozenset({"transactions:read"})


def test_principal_rejects_empty_subject() -> None:
    with pytest.raises(ValueError, match="subject must not be empty"):
        Principal(subject=" ", roles=frozenset(), permissions=frozenset())


def test_require_permissions_requires_permission_names() -> None:
    with pytest.raises(ValueError, match="at least one non-empty permission"):
        require_permissions()

    with pytest.raises(ValueError, match="at least one non-empty permission"):
        require_permissions(" ")


def test_unconfigured_dependency_fails_closed() -> None:
    dependency = require_permissions("transactions:write")

    with pytest.raises(SecurityNotConfiguredError):
        asyncio.run(dependency())
