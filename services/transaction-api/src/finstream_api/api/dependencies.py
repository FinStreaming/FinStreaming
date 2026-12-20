from fastapi import Request

from finstream_api.services.transactions import TransactionService


def get_transaction_service(request: Request) -> TransactionService:
    """Return the service configured for this application."""
    return request.app.state.transaction_service
