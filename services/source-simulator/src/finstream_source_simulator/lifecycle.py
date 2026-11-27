
# Lets start creating a lifecycle and logic for the events.
# Defination: A lifecycle is a sequence of stages that an object goes through from its creation to its destruction. In the context of events, a lifecycle would define the different states an event can be in, and the transitions between those states.


# Our lifecycle will be based on the following stages:
# 1. PAYMENT_INITIATED: The payment process has started.
# 2. PAYMENT_AUTHORIZED: The payment has been authorized by the payment processor.  
# 3. PAYMENT_DECLINED: The payment has been declined by the payment processor.
# 4. PAYMENT_CAPTURED: The payment has been captured by the payment processor.
# 5. PAYMENT_SETTLED: The payment has been settled and the funds have been transferred to the merchant.
# 6. REFUND_INITIATED: The refund process has started.
# 7. PAYMENT_REFUNDED: The payment has been refunded.


# The lifecycle will define the possible transitions between these stages.
# 1. PAYMENT_INITIATED -> PAYMENT_AUTHORIZED
# 2. PAYMENT_AUTHORIZED -> PAYMENT_CAPTURED
# 3. PAYMENT_CAPTURED -> PAYMENT_SETTLED

# The above lifecycle is a simplified version of a payment lifecycle. In reality, there may be more stages and transitions depending on the specific requirements of the payment system.

# We will have 3 main scenarios for the lifecycle:
# 1. Successful Payment: The payment goes through the stages of PAYMENT_INITIATED, PAYMENT_AUTHORIZED, PAYMENT_CAPTURED and PAYMENT_SETTLED.
# 2. Declined Payment: The payment goes through the stages of PAYMENT_INITIATED and PAYMENT_DECLINED.
# 3. Refunded Payment: The payment goes through the stages of PAYMENT_INITIATED, PAYMENT_AUTHORIZED, PAYMENT_CAPTURED, PAYMENT_SETTLED, REFUND_INITIATED and PAYMENT_REFUNDED.


# Lets start


from finstream_source_simulator.events import EventType, TransactionEvent

from typing import Callable, Final, Literal
# Final is a type hint that indicates that a variable or attribute is intended to be constant and should not be reassigned. In this case, it means that the LIFECYCLE_STAGES variable is a constant and should not be modified after its initial assignment.
# Example usage of Final is to define a constant value that should not be changed, such as a configuration setting or a fixed value used throughout the codebase. By using Final, developers can signal their intention to keep the value constant and prevent accidental reassignment.
from datetime import datetime, timedelta
from uuid import UUID, uuid4

# Literal is a type hint that indicates that a value must be exactly equal to the specified literal value. In this case, it means that the schema_version field must always be equal to 1.

LifecycleScenario = Literal["successful_payment", "declined_payment", "refunded_payment"]


##ATG Method :


SCENARIO_EVENT_TYPES: Final[
    dict[LifecycleScenario, tuple[EventType, ...]]
] = {
    "successful_payment": (
        EventType.PAYMENT_INITIATED,
        EventType.PAYMENT_AUTHORIZED,
        EventType.PAYMENT_CAPTURED,
        EventType.PAYMENT_SETTLED
    ),
    "declined_payment": (
        EventType.PAYMENT_INITIATED,
        EventType.PAYMENT_DECLINED
    ),
    "refunded_payment": (
        EventType.PAYMENT_INITIATED,
        EventType.PAYMENT_AUTHORIZED,
        EventType.PAYMENT_CAPTURED,
        EventType.PAYMENT_SETTLED,
        EventType.REFUND_INITIATED,
        EventType.PAYMENT_REFUNDED
    )
}

# Here the output of the above code is a dictionary that maps each lifecycle scenario to a tuple of event types that represent the stages of that scenario. The keys of the dictionary are the names of the scenarios, and the values are tuples of EventType values that represent the stages of that scenario. The use of Final indicates that this dictionary is intended to be constant and should not be modified after its initial assignment.
# Output: {
#     "successful_payment": (
#         <EventType.PAYMENT_INITIATED>,
#         <EventType.PAYMENT_AUTHORIZED>,
#         <EventType.PAYMENT_CAPTURED>,
#         <EventType.PAYMENT_SETTLED>
#     ),
#     "declined_payment": (
#         <EventType.PAYMENT_INITIATED>,
#         <EventType.PAYMENT_DECLINED>
#     ),
#     "refunded_payment": (
#         <EventType.PAYMENT_INITIATED>,
#         <EventType.PAYMENT_AUTHORIZED>,
#         <EventType.PAYMENT_CAPTURED>,
#         <EventType.PAYMENT_SETTLED>,
#         <EventType.REFUND_INITIATED>,
#         <EventType.PAYMENT_REFUNDED>
#     )
# }

# Saw the output in the terminal
# Set-Location '<location>\services\source-simulator'
# $env:PYTHONPATH = '.\src'
# python -c "from finstream_source_simulator.lifecycle import SCENARIO_EVENT_TYPES; [print(name, [event.value for event in events]) for name, events in SCENARIO_EVENT_TYPES.items()]"



def _validate_utc_start_time(start_time: datetime) -> None:
    if start_time.tzinfo is None or start_time.utcoffset() is None:
        raise ValueError("start_time must be timezone-aware")

    if start_time.utcoffset() != timedelta(0):
        raise ValueError("start_time must be in UTC")


def _timestamp_for_sequence(start_time: datetime, event_sequence: int) -> datetime:
    """
    Calculate the timestamp for a given event sequence based on the start time.
    Each event is assumed to occur 1 second after the previous one.
    """
    _validate_utc_start_time(start_time)
    
    if event_sequence < 1:
        raise ValueError("event_sequence must be greater than or equal to 1")
    
    return start_time + timedelta(seconds=event_sequence - 1)



# To test in terminal:
# Set-Location '<location>\services\source-simulator'
# $env:PYTHONPATH = '.\src'
# @'
# from datetime import datetime, timezone
# from finstream_source_simulator.lifecycle import _timestamp_for_sequence

# start = datetime(2026, 11, 26, 14, 0, tzinfo=timezone.utc)
# times = [_timestamp_for_sequence(start, sequence) for sequence in range(1, 5)]

# assert all(previous < current for previous, current in zip(times, times[1:]))
# print([timestamp.isoformat() for timestamp in times])
# '@ | python -



def validate_lifecycle(
    events: list[TransactionEvent],
    scenario: LifecycleScenario,
) -> None:
    """
    Validate that the provided list of TransactionEvent instances conforms to the expected lifecycle for the given scenario.
    """
    
    if not events:
        raise ValueError("The events list cannot be empty")
    
    expected_types = SCENARIO_EVENT_TYPES.get(scenario)
    if expected_types is None:
        raise ValueError(f"Unknown scenario: {scenario}")
    
    actual_types = tuple(event.event_type for event in events)
    if actual_types != expected_types:
        raise ValueError(
            f"Event types do not match the expected lifecycle for scenario '{scenario}'. "
            f"Expected: {expected_types}, Actual: {actual_types}"
        )
        
    expected_sequences = list(range(1, len(events) + 1))
    actual_sequences = [event.event_sequence for event in events]
    if actual_sequences != expected_sequences:
        raise ValueError(
            f"Event sequences do not match the expected order. "
            f"Expected: {expected_sequences}, Actual: {actual_sequences}"
        )
        
    transaction_id = events[0].transaction_id
    if any(event.transaction_id != transaction_id for event in events):
        raise ValueError("All events must have the same transaction_id")
    
    event_ids = [event.event_id for event in events]
    if len(event_ids) != len(set(event_ids)):
        raise ValueError("All events must have unique event_id values")
    
    for event in events:
        _validate_utc_start_time(event.occurred_at)
        
    for previous, current in zip(events, events[1:]):
        if current.occurred_at <= previous.occurred_at:
            raise ValueError(
                "Event timestamps must be strictly increasing"
            )







def build_lifecycle(
    scenario: LifecycleScenario,
    *,
    transaction_id: UUID,
    amount_minor: int,
    currency: str,
    customer_ref: str,
    merchant_ref: str,
    start_time: datetime,
    uuid_factory: Callable[[], UUID] = uuid4,
) -> list[TransactionEvent]:
    """
    Build a lifecycle of TransactionEvent instances based on the specified scenario.
    """
    
    event_types = SCENARIO_EVENT_TYPES.get(scenario)
    if event_types is None:
        raise ValueError(f"Unknown scenario: {scenario}")
    
    _validate_utc_start_time(start_time)
    correlation_id = uuid_factory()
    
    events = [
        TransactionEvent(
            event_id=uuid_factory(),
            transaction_id=transaction_id,
            event_type=event_type,
            event_sequence=sequence,
            occurred_at=_timestamp_for_sequence(start_time, sequence),
            amount_minor=amount_minor,
            currency=currency,
            customer_ref=customer_ref,
            merchant_ref=merchant_ref,
            correlation_id=correlation_id,
            idempotency_key=uuid_factory(),
        )
        for sequence, event_type in enumerate(event_types, start=1)
    ]
    
    validate_lifecycle(events, scenario)
    return events


    
# To test in terminal:
# Set-Location '<location>\services\source-simulator'
# $env:PYTHONPATH = '.\src'
# @'
# from datetime import datetime, timezone
# from uuid import uuid4
# from finstream_source_simulator.lifecycle import build_lifecycle

# events = build_lifecycle(
#     "successful_payment",
#     transaction_id=uuid4(),
#     amount_minor=125000,
#     currency="INR",
#     customer_ref="CUST-00001",
#     merchant_ref="MER-00001",
#     start_time=datetime(2026, 11, 26, 14, 0, tzinfo=timezone.utc),
# )

# for event in events:
#     print(event.event_sequence, event.event_type.value, event.occurred_at.isoformat())
# '@ | python -



