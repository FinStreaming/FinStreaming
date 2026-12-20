from typing import Protocol
from uuid import UUID

from finstream_api.schemas.transactions import (
    CreateTransactionRequest,
    TransactionResponse,
)


class PersistenceNotConfiguredError(RuntimeError):
    """Raised when durable transaction storage is unavailable."""

    error_code = "PERSISTENCE_NOT_CONFIGURED"
    safe_message = "Transaction persistence is not configured."


class TransactionNotFoundError(RuntimeError):
    """Raised when a configured store confirms the transaction does not exist."""

    error_code = "TRANSACTION_NOT_FOUND"
    safe_message = "The requested transaction was not found."


class IdempotencyConflictError(RuntimeError):
    """Base error for conflicts while processing an idempotent command."""


class IdempotencyKeyReusedError(IdempotencyConflictError):
    """Raised when a scoped key is reused with a different request fingerprint."""

    error_code = "IDEMPOTENCY_KEY_REUSED"
    safe_message = "The Idempotency-Key was already used with a different request."


class IdempotencyRequestInProgressError(IdempotencyConflictError):
    """Raised when an identical command is already being processed."""

    error_code = "IDEMPOTENCY_REQUEST_IN_PROGRESS"
    safe_message = "A request with this Idempotency-Key is currently being processed."


class TransactionService(Protocol):
    """Contract implemented by transaction-service backends."""

    async def create_transaction(
        self,
        request: CreateTransactionRequest,
        *,
        principal_subject: str,
        idempotency_key: UUID,
        request_fingerprint: str,
    ) -> TransactionResponse: ...

    async def get_transaction(
        self,
        transaction_id: UUID,
    ) -> TransactionResponse: ...


class UnconfiguredTransactionService:
    """Fail-closed service used until durable storage is integrated."""

    async def create_transaction(
        self,
        request: CreateTransactionRequest,
        *,
        principal_subject: str,
        idempotency_key: UUID,
        request_fingerprint: str,
    ) -> TransactionResponse:
        raise PersistenceNotConfiguredError

    async def get_transaction(
        self,
        transaction_id: UUID,
    ) -> TransactionResponse:
        raise PersistenceNotConfiguredError
