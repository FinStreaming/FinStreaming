"""Run the Source Simulator and print generated transaction events as JSON."""

import argparse
import json
import sys
from collections.abc import Sequence

from finstream_source_simulator.generator import generate_events


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic FinStream transaction events.")
    parser.add_argument("--count", type=int, default=100, help="number of transactions to generate")
    parser.add_argument("--seed", type=int, default=42, help="seed for repeatable event data")
    parser.add_argument(
        "--scenario",
        choices=("success", "declined", "refunded", "mixed"),
        default="mixed",
        help="transaction lifecycle scenario",
    )
    arguments = parser.parse_args(argv)

    if arguments.count < 0:
        parser.error("--count must be greater than or equal to zero")

    events = generate_events(
        count=arguments.count,
        seed=arguments.seed,
        scenario=arguments.scenario,
    )
    json.dump(events, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
