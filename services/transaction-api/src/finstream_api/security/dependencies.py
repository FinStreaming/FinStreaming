"""FastAPI-compatible authorization dependency interface and safe stub."""

from collections.abc import Awaitable, Callable

from finstream_api.security.contracts import Principal, SecurityNotConfiguredError

PermissionDependency = Callable[..., Awaitable[Principal]]


def require_permissions(*permissions: str) -> PermissionDependency:
    """Create a protected-route dependency pending identity integration."""
    if not permissions or any(not permission.strip() for permission in permissions):
        raise ValueError("at least one non-empty permission is required")

    async def dependency() -> Principal:
        raise SecurityNotConfiguredError

    return dependency
