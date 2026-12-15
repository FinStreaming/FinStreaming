import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from finstream_api.security import SecurityNotConfiguredError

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


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers for the FastAPI application."""
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(SecurityNotConfiguredError, handle_security_not_configured)
    app.add_exception_handler(Exception, handle_unexpected_error)
