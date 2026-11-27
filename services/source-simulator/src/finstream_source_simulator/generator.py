from typing import Final, Literal

from finstream_source_simulator.lifecycle import LifecycleScenario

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
