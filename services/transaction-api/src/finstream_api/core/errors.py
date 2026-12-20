import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from finstream_api.security import SecurityNotConfiguredError
from finstream_api.services.idempotency import (
    IdempotencyKeyRequiredError,
    InvalidIdempotencyKeyError,
)
from finstream_api.services.transactions import (
    IdempotencyConflictError,
    PersistenceNotConfiguredError,
    TransactionNotFoundError,
)

logger = logging.getLogger(__name__)


def create_error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    message: str,
) -> JSONResponse:
    """Create a standardized error response."""
    correlation_id = request.state.correlation_id
    error_response = {
        "error": {
            "code": code,
            "message": message,
            "correlation_id": correlation_id,
            "details": [],
        }
    }
    return JSONResponse(
        status_code=status_code,
        content=error_response,
        headers={"X-Correlation-ID": correlation_id},
    )


async def handle_validation_error(
    request: Request,
    _exception: RequestValidationError,
) -> JSONResponse:
    """Handle validation errors and return a safe error response."""
    logger.warning(
        "Request validation failed",
        extra={"correlation_id": request.state.correlation_id},
    )
    return create_error_response(
        request,
        status_code=422,
        code="VALIDATION_ERROR",
        message="The request is invalid.",
    )


async def handle_security_not_configured(
    request: Request,
    exception: SecurityNotConfiguredError,
) -> JSONResponse:
    """Handle security not configured errors and return a safe error response."""
    logger.error(
        "Security dependency is not configured",
        extra={"correlation_id": request.state.correlation_id},
    )
    return create_error_response(
        request,
        status_code=503,
        code=exception.error_code,
        message=exception.safe_message,
    )


async def handle_unexpected_error(
    request: Request,
    exception: Exception,
) -> JSONResponse:
    """Handle unexpected errors and return a safe error response."""
    logger.error(
        "Unhandled application error",
        extra={
            "correlation_id": request.state.correlation_id,
            "exception_type": type(exception).__name__,
        },
    )
    return create_error_response(
        request,
        status_code=500,
        code="INTERNAL_SERVER_ERROR",
        message="An unexpected error occurred.",
    )


def handle_transaction_not_found(
    request: Request,
    exception: TransactionNotFoundError,
) -> JSONResponse:
    """Handle transaction not found errors and return a safe error response."""
    logger.warning(
        "Transaction not found",
        extra={"correlation_id": request.state.correlation_id},
    )
    return create_error_response(
        request,
        status_code=404,
        code=exception.error_code,
        message=exception.safe_message,
    )


def handle_persistence_not_configured(
    request: Request,
    exception: PersistenceNotConfiguredError,
) -> JSONResponse:
    """Handle persistence not configured errors and return a safe error response."""
    logger.error(
        "Persistence is not configured",
        extra={"correlation_id": request.state.correlation_id},
    )
    return create_error_response(
        request,
        status_code=503,
        code=exception.error_code,
        message=exception.safe_message,
    )


def handle_idempotency_conflict(
    request: Request,
    exception: IdempotencyConflictError,
) -> JSONResponse:
    """Handle idempotency conflicts with a safe conflict response."""
    logger.warning(
        "Idempotency conflict",
        extra={
            "correlation_id": request.state.correlation_id,
            "error_code": exception.error_code,
        },
    )
    return create_error_response(
        request,
        status_code=409,
        code=exception.error_code,
        message=exception.safe_message,
    )


def handle_idempotency_key_required(
    request: Request,
    exception: IdempotencyKeyRequiredError,
) -> JSONResponse:
    """Handle a missing idempotency key with a safe client error."""
    return create_error_response(
        request,
        status_code=400,
        code=exception.error_code,
        message=exception.safe_message,
    )


def handle_invalid_idempotency_key(
    request: Request,
    exception: InvalidIdempotencyKeyError,
) -> JSONResponse:
    """Handle an invalid idempotency key without echoing its value."""
    return create_error_response(
        request,
        status_code=400,
        code=exception.error_code,
        message=exception.safe_message,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers for the FastAPI application."""
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(SecurityNotConfiguredError, handle_security_not_configured)
    app.add_exception_handler(Exception, handle_unexpected_error)
    app.add_exception_handler(TransactionNotFoundError, handle_transaction_not_found)
    app.add_exception_handler(PersistenceNotConfiguredError, handle_persistence_not_configured)
    app.add_exception_handler(IdempotencyConflictError, handle_idempotency_conflict)
    app.add_exception_handler(
        IdempotencyKeyRequiredError,
        handle_idempotency_key_required,
    )
    app.add_exception_handler(
        InvalidIdempotencyKeyError,
        handle_invalid_idempotency_key,
    )
