from datetime import datetime, timedelta
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

AmountMinor = Annotated[
    int, Field(gt=0, strict=True, description="Amount in minor units must be positive")
]

CurrencyCode = Annotated[
    str,
    Field(
        min_length=3,
        max_length=3,
        pattern=r"^[A-Z]{3}$",
        description="Currency code must be a 3-letter ISO code",
    ),
]


class CreateTransactionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_minor: AmountMinor
    currency: CurrencyCode
    customer_ref: str
    merchant_ref: str


class TransactionStatus(StrEnum):
    CREATED = "CREATED"
    PENDING = "PENDING"
    CANCELLED = "CANCELLED"
    AUTHORIZED = "AUTHORIZED"
    DECLINED = "DECLINED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"
    CAPTURED = "CAPTURED"
    VOIDED = "VOIDED"
    SETTLEMENT_PENDING = "SETTLEMENT_PENDING"
    REFUND_PENDING = "REFUND_PENDING"
    SETTLED = "SETTLED"
    SETTLEMENT_FAILED = "SETTLEMENT_FAILED"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED"
    REFUNDED = "REFUNDED"
    CHARGEBACK_OPEN = "CHARGEBACK_OPEN"


class TransactionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_id: UUID
    status: TransactionStatus
    amount_minor: AmountMinor
    currency: CurrencyCode
    customer_ref: str
    merchant_ref: str
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def validate_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must be timezone-aware")
        if value.utcoffset() != timedelta(0):
            raise ValueError("Timestamp must be in UTC")
        return value
