import finstream_api.db.models as models
from finstream_api.db.base import Base

EXPECTED_TABLES = {
    "currency_codes",
    "customers",
    "merchants",
    "operational_accounts",
    "devices",
    "transactions",
    "payment_attempts",
    "outbox_events",
    "idempotency_records",
}


def test_all_models_register_with_shared_metadata() -> None:
    assert models.Base is Base
    assert set(Base.metadata.tables) == EXPECTED_TABLES
