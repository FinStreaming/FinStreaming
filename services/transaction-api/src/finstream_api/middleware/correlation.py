from uuid import UUID, uuid4

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

CORRELATION_ID_HEADER = "X-Correlation-ID"


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Middleware to handle correlation IDs for incoming requests."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Extract the correlation ID from the request headers
        correlation_id = request.headers.get(CORRELATION_ID_HEADER)

        # If no correlation ID is provided, generate a new UUIDv4
        if correlation_id is None:
            correlation_id = str(uuid4())
        else:
            # Normalize the correlation ID to lowercase
            correlation_id = correlation_id.lower()

            # Validate the provided correlation ID
            try:
                parsed_id = UUID(correlation_id)
                if parsed_id.version != 4 or str(parsed_id) != correlation_id:
                    raise ValueError("Correlation ID must be a canonical UUIDv4.")
            except ValueError:
                # Return a safe error response without exposing the invalid ID
                error_response = {
                    "error": {
                        "code": "INVALID_CORRELATION_ID",
                        "message": "The provided correlation ID is invalid.",
                        "correlation_id": str(uuid4()),  # Generate a new safe correlation ID
                        "details": [],
                    }
                }
                return JSONResponse(
                    status_code=400,
                    content=error_response,
                    headers={CORRELATION_ID_HEADER: error_response["error"]["correlation_id"]},
                )

        # Add the correlation ID to the request state for downstream access
        request.state.correlation_id = correlation_id

        # Proceed with the request and get the response
        response = await call_next(request)

        # Add the correlation ID to the response headers
        response.headers[CORRELATION_ID_HEADER] = correlation_id

        return response
