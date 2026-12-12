"""Shared security contracts for the FinStream transaction API."""

from finstream_api.security.contracts import Principal, SecurityNotConfiguredError
from finstream_api.security.dependencies import require_permissions

__all__ = ["Principal", "SecurityNotConfiguredError", "require_permissions"]
