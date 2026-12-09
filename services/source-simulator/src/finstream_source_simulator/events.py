# A proposed event contract:


# | Field | Purpose | Example |
# |--------|--------|--------|
# | event\_id | Unique event identifier | UUID |
# | transaction\_id | Common ID across lifecycle | UUID |
# | event\_type | Event category | PAYMENT\_CAPTURED |
# | event\_sequence | Sequence within transaction | 3 |
# | occurred\_at | Event time in UTC | ISO-8601 timestamp |
# | amount\_minor | Amount in smallest currency unit | 125000 |
# | currency | ISO currency code | INR |
# | customer\_ref | Synthetic customer reference | CUST-00001 |
# | merchant\_ref | Synthetic merchant reference | MER-00001 |
# | source\_system | Origin of event | payment-simulator |
# | schema\_version | Contract version | 1 |
# | correlation\_id | Links related processing events | UUID |
# | idempotency\_key | Helps prevent duplicate processing | UUID |

# So the above table is a proposed event contract, i will implement the same
# Why use pydantic?
# Because it provides data validation and settings management using Python type annotations. It allows us to define data models with type hints, and it automatically validates the data against those types. This can help catch errors early and ensure that the data being processed adheres to the expected structure.
# other options are marshmallow, dataclasses, attrs, cerberus, voluptuous, schematics, colander, trafaret, pydantic-core, fastapi, django-rest-framework, jsonschema, and more. But pydantic is widely used and has good community support.


# ATG coding starts here

# StrEnum is a class in the enum module that allows you to create enumerations where the members are also subclasses of str. This means that the members of the enumeration can be compared to strings and can be used in contexts where strings are expected. In this case, it is used to define the EventType enumeration, which represents different types of events in the transaction lifecycle.
import uuid

# what does optional mean? Optional is a type hint that indicates that a value can either be of the specified type or None. In this case, it means that the correlation_id and idempotency_key fields is UUID , respectively, or they can be None if not provided.
# Literal is a type hint that indicates that a value must be exactly equal to the specified literal value. In this case, it means that the schema_version field must always be equal to 1.
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventType(StrEnum):
    PAYMENT_INITIATED = "PAYMENT_INITIATED"
    PAYMENT_AUTHORIZED = "PAYMENT_AUTHORIZED"
    PAYMENT_DECLINED = "PAYMENT_DECLINED"
    PAYMENT_CAPTURED = "PAYMENT_CAPTURED"
    PAYMENT_SETTLED = "PAYMENT_SETTLED"
    REFUND_INITIATED = "REFUND_INITIATED"
    PAYMENT_REFUNDED = "PAYMENT_REFUNDED"


class TransactionEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    # This configuration ensures that any extra fields not defined in the model will raise a validation error, and the model instances are immutable (frozen), meaning their attributes cannot be changed after creation.
    event_id: uuid.UUID = Field(default_factory=uuid.uuid4, description="Unique event identifier")
    transaction_id: uuid.UUID = Field(..., description="Common ID across lifecycle")
    event_type: EventType = Field(..., description="Event category")
    event_sequence: int = Field(
        ..., ge=1, description="Sequence number must be greater than or equal to 1"
    )
    occurred_at: datetime = Field(..., description="Event time in UTC, must be timezone-aware")
    amount_minor: int = Field(..., ge=0, description="Amount in minor units must be non-negative")
    currency: str = Field(
        ...,
        min_length=3,
        max_length=3,
        description="Currency code must be a 3-letter ISO code",
        pattern=r"^[A-Z]{3}$",
    )
    customer_ref: str = Field(..., description="Synthetic customer reference")
    merchant_ref: str = Field(..., description="Synthetic merchant reference")
    source_system: str = Field(
        default="payment-simulator",
        description="Origin of event",
    )
    schema_version: Literal[1] = 1
    correlation_id: uuid.UUID | None = Field(
        default=None,
        description="Links related processing events",
    )
    idempotency_key: uuid.UUID | None = Field(
        default=None, description="Helps prevent duplicate processing"
    )

    @field_validator("occurred_at")
    @classmethod
    def validate_occurred_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")

        if value.utcoffset() != timedelta(0):
            raise ValueError("occurred_at must be in UTC")

        return value
