"""Server-side role-to-permission policy."""

from collections.abc import Iterable

TRANSACTIONS_READ = "transactions:read"
TRANSACTIONS_WRITE = "transactions:write"

_ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "Administrator": frozenset({TRANSACTIONS_READ, TRANSACTIONS_WRITE}),
    "Developer": frozenset({TRANSACTIONS_READ, TRANSACTIONS_WRITE}),
    "Data Engineer": frozenset({TRANSACTIONS_READ}),
    "Risk Analyst": frozenset({TRANSACTIONS_READ}),
    "Finance Analyst": frozenset({TRANSACTIONS_READ}),
    "Read-only Viewer": frozenset({TRANSACTIONS_READ}),
}


class UnknownRoleError(ValueError):
    """Raised when a role is not recognized by the policy."""


def permissions_for_roles(
    roles: Iterable[str],
    *,
    environment: str,
) -> frozenset[str]:
    """Return effective permissions for recognized roles in this environment."""
    effective_permissions: set[str] = set()

    for role in roles:
        role_permissions = _ROLE_PERMISSIONS.get(role)
        if role_permissions is None:
            raise UnknownRoleError("An unrecognized role was provided.")

        if role == "Developer" and environment.casefold() not in {
            "development",
            "test",
        }:
            # Developers only have permissions in development or test environments.
            role_permissions = role_permissions - {TRANSACTIONS_WRITE}

        effective_permissions.update(role_permissions)

    return frozenset(effective_permissions)
