from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status

from finstream_api.api.dependencies import get_transaction_service
from finstream_api.schemas.transactions import (
    CreateTransactionRequest,
    TransactionResponse,
)
from finstream_api.security import Principal, require_permissions
from finstream_api.services.idempotency import (
    calculate_request_fingerprint,
    parse_idempotency_key,
)
from finstream_api.services.transactions import TransactionService

router = APIRouter(prefix="/transactions", tags=["transactions"])

require_transaction_write = require_permissions("transactions:write")
require_transaction_read = require_permissions("transactions:read")

TransactionWriter = Annotated[
    Principal,
    Depends(require_transaction_write),
]
TransactionReader = Annotated[
    Principal,
    Depends(require_transaction_read),
]
TransactionServiceDependency = Annotated[
    TransactionService,
    Depends(get_transaction_service),
]


@router.post(
    "",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    openapi_extra={
        "parameters": [
            {
                "name": "Idempotency-Key",
                "in": "header",
                "required": True,
                "schema": {"type": "string", "format": "uuid"},
                "description": "Canonical UUID version 4 used to deduplicate this request.",
            }
        ]
    },
    responses={
        status.HTTP_400_BAD_REQUEST: {"description": "Invalid idempotency key."},
        status.HTTP_401_UNAUTHORIZED: {"description": "Authentication required."},
        status.HTTP_403_FORBIDDEN: {"description": "Permission denied."},
        status.HTTP_409_CONFLICT: {"description": "Idempotency conflict."},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"description": "Invalid request body."},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Security or transaction persistence is unavailable."
        },
    },
)
async def create_transaction(
    payload: CreateTransactionRequest,
    response: Response,
    principal: TransactionWriter,
    service: TransactionServiceDependency,
    request: Request,
) -> TransactionResponse:
    """Create a new transaction."""
    parsed_key = parse_idempotency_key(request.headers.get("Idempotency-Key"))
    fingerprint = calculate_request_fingerprint(payload)

    transaction = await service.create_transaction(
        request=payload,
        principal_subject=principal.subject,
        idempotency_key=parsed_key,
        request_fingerprint=fingerprint,
    )

    response.headers["Location"] = f"/api/v1/transactions/{transaction.transaction_id}"
    return transaction


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"description": "Authentication required."},
        status.HTTP_403_FORBIDDEN: {"description": "Permission denied."},
        status.HTTP_404_NOT_FOUND: {"description": "Transaction not found."},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Security or transaction persistence is unavailable."
        },
    },
)
async def get_transaction(
    transaction_id: UUID,
    _principal: TransactionReader,
    service: TransactionServiceDependency,
) -> TransactionResponse:
    """Retrieve a transaction by its ID."""
    transaction = await service.get_transaction(transaction_id)
    return transaction
