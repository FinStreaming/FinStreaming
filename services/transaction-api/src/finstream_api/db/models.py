from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from finstream_api.db.base import Base


class CurrencyCode(Base):
    __tablename__ = "currency_codes"

    currency_code: Mapped[str] = mapped_column(String(3), primary_key=True)
    currency_name: Mapped[str] = mapped_column(Text, nullable=False)
    minor_unit_exponent: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False)


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (UniqueConstraint("customer_ref"),)

    customer_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    customer_ref: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Merchant(Base):
    __tablename__ = "merchants"
    __table_args__ = (UniqueConstraint("merchant_ref"),)

    merchant_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    merchant_ref: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OperationalAccount(Base):
    __tablename__ = "operational_accounts"
    __table_args__ = (
        UniqueConstraint("account_ref"),
        UniqueConstraint("account_id", "customer_id"),
        CheckConstraint(
            "updated_at >= created_at",
            name="updated_at_not_before_created_at",
        ),
        Index("ix_operational_accounts_customer_id", "customer_id"),
    )

    account_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    customer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.customer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    account_ref: Mapped[str] = mapped_column(Text, nullable=False)
    account_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (
        UniqueConstraint("device_ref"),
        UniqueConstraint("device_id", "customer_id"),
        Index("ix_devices_customer_id", "customer_id"),
    )

    device_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    customer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.customer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    device_ref: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_account_id", "customer_id"],
            ["operational_accounts.account_id", "operational_accounts.customer_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["device_id", "customer_id"],
            ["devices.device_id", "devices.customer_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("amount_minor > 0", name="positive_amount"),
        CheckConstraint(
            "status IN ("
            "'CREATED', 'PENDING', 'CANCELLED', 'AUTHORIZED', 'DECLINED', "
            "'FAILED', 'EXPIRED', 'CAPTURED', 'VOIDED', 'SETTLEMENT_PENDING', "
            "'REFUND_PENDING', 'SETTLED', 'SETTLEMENT_FAILED', "
            "'PARTIALLY_REFUNDED', 'REFUNDED', 'CHARGEBACK_OPEN'"
            ")",
            name="valid_status",
        ),
        CheckConstraint(
            "updated_at >= created_at",
            name="updated_at_not_before_created_at",
        ),
        Index("ix_transactions_customer_id_created_at", "customer_id", "created_at"),
        Index("ix_transactions_merchant_id_created_at", "merchant_id", "created_at"),
        Index("ix_transactions_status_created_at", "status", "created_at"),
        Index(
            "ix_transactions_source_account_id_customer_id",
            "source_account_id",
            "customer_id",
        ),
        Index("ix_transactions_device_id_customer_id", "device_id", "customer_id"),
        Index("ix_transactions_currency_code", "currency_code"),
    )

    transaction_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    customer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.customer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    merchant_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("merchants.merchant_id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_account_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )
    device_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency_code: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currency_codes.currency_code", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PaymentAttempt(Base):
    __tablename__ = "payment_attempts"
    __table_args__ = (
        UniqueConstraint("transaction_id", "attempt_number"),
        CheckConstraint("attempt_number >= 1", name="positive_attempt_number"),
        CheckConstraint(
            "updated_at >= created_at",
            name="updated_at_not_before_created_at",
        ),
    )

    attempt_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    transaction_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transactions.transaction_id", ondelete="RESTRICT"),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        CheckConstraint("event_sequence >= 1", name="positive_event_sequence"),
        CheckConstraint("schema_version >= 1", name="positive_schema_version"),
        Index("ix_outbox_events_transaction_id", "transaction_id"),
    )

    event_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    transaction_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transactions.transaction_id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (
        UniqueConstraint(
            "principal_subject",
            "http_method",
            "operation",
            "idempotency_key",
        ),
        CheckConstraint(
            "request_fingerprint ~ '^[0-9a-f]{64}$'",
            name="valid_request_fingerprint",
        ),
        Index("ix_idempotency_records_transaction_id", "transaction_id"),
    )

    idempotency_record_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
    )
    principal_subject: Mapped[str] = mapped_column(Text, nullable=False)
    http_method: Mapped[str] = mapped_column(Text, nullable=False)
    operation: Mapped[str] = mapped_column(Text, nullable=False)
    idempotency_key: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    transaction_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transactions.transaction_id", ondelete="RESTRICT"),
        nullable=False,
    )
    response_status: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    response_body: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
