import unittest
from datetime import datetime, timedelta, timezone

from finstream_source_simulator.generator import (
    resolve_lifecycle_scenario,
    validate_generation_inputs,
)


class TestGeneratorScenarioMapping(unittest.TestCase):
    def test_resolves_fixed_scenarios_to_lifecycle_scenarios(self) -> None:
        self.assertEqual(
            resolve_lifecycle_scenario("success"),
            "successful_payment",
        )
        self.assertEqual(
            resolve_lifecycle_scenario("declined"),
            "declined_payment",
        )
        self.assertEqual(
            resolve_lifecycle_scenario("refunded"),
            "refunded_payment",
        )

    def test_mixed_scenario_is_left_for_per_transaction_selection(self) -> None:
        self.assertIsNone(resolve_lifecycle_scenario("mixed"))

    def test_rejects_unknown_scenario(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown scenario"):
            resolve_lifecycle_scenario("unknown")


class TestGenerationInputValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.start_time = datetime(2026, 11, 27, 0, 0, tzinfo=timezone.utc)

    def test_accepts_zero_count_and_valid_inputs(self) -> None:
        validate_generation_inputs(0, "mixed", self.start_time)

    def test_rejects_negative_count(self) -> None:
        with self.assertRaisesRegex(ValueError, "count must be greater than"):
            validate_generation_inputs(-1, "success", self.start_time)

    def test_rejects_non_integer_count(self) -> None:
        for count in (True, 1.5, "2"):
            with self.subTest(count=count):
                with self.assertRaisesRegex(TypeError, "count must be an integer"):
                    validate_generation_inputs(count, "success", self.start_time)

    def test_rejects_unknown_scenario(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown scenario"):
            validate_generation_inputs(1, "unknown", self.start_time)

    def test_rejects_naive_start_time(self) -> None:
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            validate_generation_inputs(1, "success", datetime(2026, 11, 27))

    def test_rejects_non_utc_start_time(self) -> None:
        non_utc_start_time = datetime(
            2026,
            11,
            27,
            5,
            30,
            tzinfo=timezone(timedelta(hours=5, minutes=30)),
        )
        with self.assertRaisesRegex(ValueError, "must be in UTC"):
            validate_generation_inputs(1, "success", non_utc_start_time)

    def test_rejects_non_datetime_start_time(self) -> None:
        with self.assertRaisesRegex(TypeError, "start_time must be a datetime"):
            validate_generation_inputs(1, "success", "2026-11-27T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
