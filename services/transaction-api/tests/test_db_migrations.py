import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from jsonschema import FormatChecker, validate
from sqlalchemy import Engine, create_engine, insert, inspect, select
from sqlalchemy.exc import IntegrityError
from testcontainers.community.postgres import PostgresContainer

from finstream_api.db.base import Base
from finstream_api.db.models import (
    CurrencyCode,
    Customer,
    Device,
    IdempotencyRecord,
    Merchant,
    OperationalAccount,
    OutboxEvent,
    PaymentAttempt,
    Transaction,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
EVENT_SCHEMA_PATH = REPOSITORY_ROOT / "contracts" / "events" / "transaction-event-v1.schema.json"
CORE_TABLES = {
    "currency_codes",
    "customers",
    "merchants",
    "operational_accounts",
    "devices",
    "transactions",
    "payment_attempts",
}
ALL_TABLES = CORE_TABLES | {"outbox_events", "idempotency_records"}
CREATED_AT = datetime(2026, 1, 1, tzinfo=UTC)


def _alembic_config() -> Config:
    return Config(str(REPOSITORY_ROOT / "alembic.ini"))


@pytest.fixture
def postgres_database(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, Engine]]:
    with PostgresContainer(
        "postgres:17",
        username="test",
        password="test",
        dbname="finstream",
        driver="psycopg",
    ) as postgres:
        database_url = postgres.get_connection_url()
        monkeypatch.setenv("DATABASE_URL", database_url)
        engine = create_engine(database_url)
        try:
            yield database_url, engine
        finally:
            engine.dispose()


def _table_names(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def _assert_insert_rejected(
    engine: Engine,
    model: type[Base],
    values: dict[str, object],
) -> None:
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(insert(model).values(**values))


def _seed_reference_rows(engine: Engine) -> dict[str, UUID]:
    ids = {
        "customer_one": uuid4(),
        "customer_two": uuid4(),
        "merchant": uuid4(),
        "account_one": uuid4(),
        "account_two": uuid4(),
        "device_one": uuid4(),
        "device_two": uuid4(),
    }

    with engine.begin() as connection:
        connection.execute(
            insert(CurrencyCode).values(
                currency_code="INR",
                currency_name="Indian Rupee",
                minor_unit_exponent=2,
                is_active=True,
            )
        )
        connection.execute(
            insert(Customer),
            [
                {
                    "customer_id": ids["customer_one"],
                    "customer_ref": "CUST-ONE",
                    "created_at": CREATED_AT,
                },
                {
                    "customer_id": ids["customer_two"],
                    "customer_ref": "CUST-TWO",
                    "created_at": CREATED_AT,
                },
            ],
        )
        connection.execute(
            insert(Merchant).values(
                merchant_id=ids["merchant"],
                merchant_ref="MERCHANT-ONE",
                created_at=CREATED_AT,
            )
        )
        connection.execute(
            insert(OperationalAccount),
            [
                {
                    "account_id": ids["account_one"],
                    "customer_id": ids["customer_one"],
                    "account_ref": "ACCOUNT-ONE",
                    "account_type": "CHECKING",
                    "status": "ACTIVE",
                    "created_at": CREATED_AT,
                    "updated_at": CREATED_AT,
                },
                {
                    "account_id": ids["account_two"],
                    "customer_id": ids["customer_two"],
                    "account_ref": "ACCOUNT-TWO",
                    "account_type": "CHECKING",
                    "status": "ACTIVE",
                    "created_at": CREATED_AT,
                    "updated_at": CREATED_AT,
                },
            ],
        )
        connection.execute(
            insert(Device),
            [
                {
                    "device_id": ids["device_one"],
                    "customer_id": ids["customer_one"],
                    "device_ref": "DEVICE-ONE",
                    "created_at": CREATED_AT,
                },
                {
                    "device_id": ids["device_two"],
                    "customer_id": ids["customer_two"],
                    "device_ref": "DEVICE-TWO",
                    "created_at": CREATED_AT,
                },
            ],
        )

    return ids


def _transaction_values(ids: dict[str, UUID], **overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "transaction_id": uuid4(),
        "customer_id": ids["customer_one"],
        "merchant_id": ids["merchant"],
        "source_account_id": None,
        "device_id": None,
        "amount_minor": 125000,
        "currency_code": "INR",
        "status": "CREATED",
        "created_at": CREATED_AT,
        "updated_at": CREATED_AT,
    }
    values.update(overrides)
    return values


@pytest.mark.integration
def test_upgrade_empty_database_to_head(postgres_database: tuple[str, Engine]) -> None:
    _, engine = postgres_database

    command.upgrade(_alembic_config(), "head")

    assert _table_names(engine) >= ALL_TABLES


@pytest.mark.integration
def test_upgrade_from_core_preserves_existing_rows(
    postgres_database: tuple[str, Engine],
) -> None:
    _, engine = postgres_database
    customer_id = uuid4()

    command.upgrade(_alembic_config(), "0001")
    with engine.begin() as connection:
        connection.execute(
            insert(Customer).values(
                customer_id=customer_id,
                customer_ref="CUST-PRESERVED",
                created_at=CREATED_AT,
            )
        )

    command.upgrade(_alembic_config(), "head")

    with engine.connect() as connection:
        customer_ref = connection.execute(
            select(Customer.customer_ref).where(Customer.customer_id == customer_id)
        ).scalar_one()

    assert customer_ref == "CUST-PRESERVED"
    assert _table_names(engine) >= ALL_TABLES


@pytest.mark.integration
def test_downgrade_and_upgrade_round_trip(postgres_database: tuple[str, Engine]) -> None:
    _, engine = postgres_database

    command.upgrade(_alembic_config(), "head")
    command.downgrade(_alembic_config(), "base")
    assert CORE_TABLES.isdisjoint(_table_names(engine))

    command.upgrade(_alembic_config(), "head")
    assert _table_names(engine) >= ALL_TABLES


@pytest.mark.integration
def test_postgres_rejects_invalid_rows_and_round_trips_outbox_payload(
    postgres_database: tuple[str, Engine],
) -> None:
    _, engine = postgres_database
    command.upgrade(_alembic_config(), "head")
    ids = _seed_reference_rows(engine)

    _assert_insert_rejected(
        engine,
        Customer,
        {
            "customer_id": uuid4(),
            "customer_ref": "CUST-ONE",
            "created_at": CREATED_AT,
        },
    )
    _assert_insert_rejected(
        engine,
        Merchant,
        {
            "merchant_id": uuid4(),
            "merchant_ref": "MERCHANT-ONE",
            "created_at": CREATED_AT,
        },
    )
    _assert_insert_rejected(
        engine,
        OperationalAccount,
        {
            "account_id": uuid4(),
            "customer_id": ids["customer_one"],
            "account_ref": "ACCOUNT-ONE",
            "account_type": "CHECKING",
            "status": "ACTIVE",
            "created_at": CREATED_AT,
            "updated_at": CREATED_AT,
        },
    )
    _assert_insert_rejected(
        engine,
        Device,
        {
            "device_id": uuid4(),
            "customer_id": ids["customer_one"],
            "device_ref": "DEVICE-ONE",
            "created_at": CREATED_AT,
        },
    )

    invalid_transactions = (
        {"amount_minor": 0},
        {"status": "NOT_A_TRANSACTION_STATUS"},
        {"customer_id": uuid4()},
        {"source_account_id": ids["account_two"]},
        {"device_id": ids["device_two"]},
        {"updated_at": CREATED_AT - timedelta(seconds=1)},
    )
    for overrides in invalid_transactions:
        _assert_insert_rejected(
            engine,
            Transaction,
            _transaction_values(ids, **overrides),
        )

    transaction_id = uuid4()
    event_id = uuid4()
    idempotency_key = uuid4()
    request_fingerprint = "a" * 64
    transaction_values = _transaction_values(
        ids,
        transaction_id=transaction_id,
        source_account_id=ids["account_one"],
        device_id=ids["device_one"],
    )
    with engine.begin() as connection:
        connection.execute(insert(Transaction).values(**transaction_values))

    attempt_values = {
        "attempt_id": uuid4(),
        "transaction_id": transaction_id,
        "attempt_number": 1,
        "status": "STARTED",
        "created_at": CREATED_AT,
        "updated_at": CREATED_AT,
    }
    with engine.begin() as connection:
        connection.execute(insert(PaymentAttempt).values(**attempt_values))
    _assert_insert_rejected(
        engine,
        PaymentAttempt,
        {**attempt_values, "attempt_id": uuid4()},
    )
    _assert_insert_rejected(
        engine,
        PaymentAttempt,
        {**attempt_values, "attempt_id": uuid4(), "attempt_number": 0},
    )

    outbox_values = {
        "event_id": uuid4(),
        "transaction_id": transaction_id,
        "event_sequence": 1,
        "event_type": "PAYMENT_INITIATED",
        "schema_version": 1,
        "payload": {},
        "occurred_at": CREATED_AT,
        "created_at": CREATED_AT,
    }
    _assert_insert_rejected(
        engine,
        OutboxEvent,
        {**outbox_values, "event_id": uuid4(), "event_sequence": 0},
    )
    _assert_insert_rejected(
        engine,
        OutboxEvent,
        {**outbox_values, "event_id": uuid4(), "schema_version": 0},
    )

    idempotency_values = {
        "idempotency_record_id": uuid4(),
        "principal_subject": "test-subject",
        "http_method": "POST",
        "operation": "/api/v1/transactions",
        "idempotency_key": idempotency_key,
        "request_fingerprint": request_fingerprint,
        "transaction_id": transaction_id,
        "response_status": None,
        "response_body": None,
        "created_at": CREATED_AT,
        "completed_at": None,
    }
    _assert_insert_rejected(
        engine,
        IdempotencyRecord,
        {**idempotency_values, "request_fingerprint": "g" * 64},
    )

    event_payload = {
        "event_id": str(event_id),
        "transaction_id": str(transaction_id),
        "event_type": "PAYMENT_INITIATED",
        "event_sequence": 1,
        "occurred_at": CREATED_AT.isoformat(),
        "amount_minor": 125000,
        "currency": "INR",
        "customer_ref": "CUST-ONE",
        "merchant_ref": "MERCHANT-ONE",
        "source_system": "payment-simulator",
        "schema_version": 1,
        "correlation_id": None,
        "idempotency_key": None,
    }
    event_schema = json.loads(EVENT_SCHEMA_PATH.read_text(encoding="utf-8"))
    validate(event_payload, event_schema, format_checker=FormatChecker())

    with engine.begin() as connection:
        connection.execute(
            insert(OutboxEvent).values(
                event_id=event_id,
                transaction_id=transaction_id,
                event_sequence=1,
                event_type="PAYMENT_INITIATED",
                schema_version=1,
                payload=event_payload,
                occurred_at=CREATED_AT,
                created_at=CREATED_AT,
            )
        )
        connection.execute(insert(IdempotencyRecord).values(**idempotency_values))

    _assert_insert_rejected(
        engine,
        IdempotencyRecord,
        {**idempotency_values, "idempotency_record_id": uuid4()},
    )

    with engine.connect() as connection:
        stored_payload = connection.execute(
            select(OutboxEvent.payload).where(OutboxEvent.event_id == event_id)
        ).scalar_one()

    assert stored_payload == event_payload
    validate(stored_payload, event_schema, format_checker=FormatChecker())
