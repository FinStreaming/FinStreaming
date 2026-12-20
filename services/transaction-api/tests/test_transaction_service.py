import asyncio
from uuid import uuid4

import pytest

from finstream_api.schemas.transactions import CreateTransactionRequest
from finstream_api.services.transactions import (
    PersistenceNotConfiguredError,
    UnconfiguredTransactionService,
)


def test_unconfigured_service_does_not_create_a_fake_transaction():
    service = UnconfiguredTransactionService()
    request = CreateTransactionRequest(
        amount_minor=125000,
        currency="INR",
        customer_ref="CUST-00001",
        merchant_ref="MER-00001",
    )

    with pytest.raises(PersistenceNotConfiguredError):
        asyncio.run(
            service.create_transaction(
                request,
                principal_subject="test-subject",
                idempotency_key=uuid4(),
                request_fingerprint="a" * 64,
            )
        )


def test_unconfigured_service_does_not_claim_transaction_is_missing():
    service = UnconfiguredTransactionService()

    with pytest.raises(PersistenceNotConfiguredError):
        asyncio.run(service.get_transaction(uuid4()))
