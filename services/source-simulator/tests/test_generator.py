import unittest

from finstream_source_simulator.generator import resolve_lifecycle_scenario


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


if __name__ == "__main__":
    unittest.main()
