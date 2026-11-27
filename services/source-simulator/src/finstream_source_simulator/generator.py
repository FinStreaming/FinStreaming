from datetime import datetime
from typing import Final, Literal

from finstream_source_simulator.lifecycle import (
    LifecycleScenario,
    _validate_utc_start_time,
)

GeneratorScenario = Literal["success", "declined", "refunded", "mixed"]

GENERATOR_SCENARIO_MAP: Final[dict[str, LifecycleScenario | None]] = {
    "success": "successful_payment",
    "declined": "declined_payment",
    "refunded": "refunded_payment",
    "mixed": None,
}
# The reason for having GENERATOR_SCENARIO_MAP is to map the generator scenario to the corresponding lifecycle scenario.


def resolve_lifecycle_scenario(scenario: str) -> LifecycleScenario | None:
    if scenario not in GENERATOR_SCENARIO_MAP:
        raise ValueError(f"Unknown scenario: {scenario}") from None
    return GENERATOR_SCENARIO_MAP[scenario]


def validate_generation_inputs(
    count: int,
    scenario: str,
    start_time: datetime,
) -> None:
    if isinstance(count, bool) or not isinstance(count, int):
        raise TypeError("count must be an integer")
    if count < 0:
        raise ValueError("count must be greater than or equal to zero")
    if not isinstance(scenario, str):
        raise TypeError("scenario must be a string")
    resolve_lifecycle_scenario(scenario)
    if not isinstance(start_time, datetime):
        raise TypeError("start_time must be a datetime")
    _validate_utc_start_time(start_time)

# the validate_generation_inputs function checks the validity of the inputs for generating events. It ensures that the count is a non-negative integer, the scenario is a recognized string, and the start_time is a timezone-aware datetime object in UTC.


