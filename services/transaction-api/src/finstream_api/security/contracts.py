"""Shared identity types and errors for the transaction API."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Principal:
    """Authenticated subject and its effective authorization attributes."""

    subject: str
    roles: frozenset[str]
    permissions: frozenset[str]

    def __post_init__(self) -> None:
        if not self.subject.strip():
            raise ValueError("subject must not be empty")

        object.__setattr__(self, "roles", frozenset(self.roles))
        object.__setattr__(self, "permissions", frozenset(self.permissions))


class SecurityNotConfiguredError(RuntimeError):
    """Raised by the shared stub until an authentication provider is integrated."""

    status_code = 503
    error_code = "SECURITY_NOT_CONFIGURED"
    safe_message = "Security is not configured."

    def __init__(self) -> None:
        super().__init__(self.safe_message)


class UnauthenticatedError(RuntimeError):
    """Raised when a request has no valid bearer credentials."""

    error_code = "UNAUTHENTICATED"
    safe_message = "Authentication is required."

    def __init__(self) -> None:
        super().__init__(self.safe_message)


class ForbiddenError(RuntimeError):
    """Raised when a request is authenticated but not authorized."""

    error_code = "FORBIDDEN"
    safe_message = "The request is not permitted."

    def __init__(self) -> None:
        super().__init__(self.safe_message)
