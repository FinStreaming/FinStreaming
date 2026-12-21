from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends

from finstream_api.security.authentication import get_current_principal
from finstream_api.security.contracts import (
    ForbiddenError,
    Principal,
)

PermissionDependency = Callable[..., Awaitable[Principal]]


def require_permissions(*permissions: str) -> PermissionDependency:
    """Create a dependency that requires every listed permission."""
    if not permissions or any(not permission.strip() for permission in permissions):
        raise ValueError("at least one non-empty permission is required")

    required_permissions = frozenset(permissions)

    async def dependency(
        principal: Annotated[Principal, Depends(get_current_principal)],
    ) -> Principal:
        if not required_permissions.issubset(principal.permissions):
            raise ForbiddenError
        return principal

    return dependency
