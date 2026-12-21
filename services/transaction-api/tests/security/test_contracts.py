import asyncio

import pytest

from finstream_api.security import (
    Principal,
    require_permissions,
)
from finstream_api.security.contracts import ForbiddenError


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


def test_permission_dependency_returns_principal_with_all_permissions() -> None:
    dependency = require_permissions("transactions:read", "transactions:write")
    principal = Principal(
        subject="user-123",
        roles={"Administrator"},
        permissions={"transactions:read", "transactions:write"},
    )

    assert asyncio.run(dependency(principal)) is principal


def test_permission_dependency_rejects_missing_permission() -> None:
    dependency = require_permissions("transactions:read", "transactions:write")
    principal = Principal(
        subject="user-123",
        roles={"Risk Analyst"},
        permissions={"transactions:read"},
    )

    with pytest.raises(ForbiddenError):
        asyncio.run(dependency(principal))
