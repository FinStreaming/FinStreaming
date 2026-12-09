import json
import unittest
from datetime import datetime, timedelta, timezone
from uuid import UUID

from finstream_source_simulator.generator import (
    GeneratorScenario,
    create_rng,
    generate_events,
    make_uuid_factory,
    resolve_lifecycle_scenario,
    validate_generation_inputs,
)
from finstream_source_simulator.events import TransactionEvent
from finstream_source_simulator.lifecycle import build_lifecycle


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


class TestDeterministicGenerationPrimitives(unittest.TestCase):
    def test_seeded_random_generators_repeat_values(self) -> None:
        first = create_rng(42)
        second = create_rng(42)

        self.assertEqual(
            [first.random() for _ in range(5)],
            [second.random() for _ in range(5)],
        )

    def test_different_seeds_produce_different_random_values(self) -> None:
        self.assertNotEqual(create_rng(42).random(), create_rng(43).random())

    def test_rejects_non_integer_seed(self) -> None:
        for seed in (True, 4.2, "42"):
            with self.subTest(seed=seed):
                with self.assertRaisesRegex(TypeError, "seed must be an integer"):
                    create_rng(seed)

    def test_uuid_factory_is_repeatable_and_unique(self) -> None:
        first_factory = make_uuid_factory(create_rng(42))
        second_factory = make_uuid_factory(create_rng(42))

        first_ids = [first_factory() for _ in range(10)]
        second_ids = [second_factory() for _ in range(10)]

        self.assertEqual(first_ids, second_ids)
        self.assertEqual(len(set(first_ids)), len(first_ids))
        self.assertTrue(all(isinstance(value, UUID) for value in first_ids))

    def test_lifecycle_uses_seeded_uuid_factory(self) -> None:
        def build_events():
            return build_lifecycle(
                "declined_payment",
                transaction_id=UUID("b68e1de9-4c19-48e4-8a45-d567723ea2f0"),
                amount_minor=125000,
                currency="INR",
                customer_ref="CUST-00001",
                merchant_ref="MER-00001",
                start_time=datetime(2026, 11, 27, tzinfo=timezone.utc),
                uuid_factory=make_uuid_factory(create_rng(42)),
            )

        first = build_events()
        second = build_events()

        self.assertEqual(
            [event.model_dump(mode="json") for event in first],
            [event.model_dump(mode="json") for event in second],
        )


class TestGenerateEvents(unittest.TestCase):
    def setUp(self) -> None:
        self.start_time = datetime(2026, 11, 27, 0, 0, tzinfo=timezone.utc)

    def test_generates_requested_transaction_count_for_each_scenario(self) -> None:
        event_counts: tuple[tuple[GeneratorScenario, int], ...] = (
            ("success", 4),
            ("declined", 2),
            ("refunded", 6),
        )
        for scenario, events_per_transaction in event_counts:
            with self.subTest(scenario=scenario):
                events = generate_events(
                    count=3,
                    seed=42,
                    scenario=scenario,
                    start_time=self.start_time,
                )
                transaction_ids = {
                    str(event["transaction_id"]) for event in events
                }

                self.assertEqual(len(events), 3 * events_per_transaction)
                self.assertEqual(len(transaction_ids), 3)

    def test_mixed_scenario_generates_supported_transaction_lifecycles(self) -> None:
        events = generate_events(
            count=12,
            seed=42,
            scenario="mixed",
            start_time=self.start_time,
        )
        events_by_transaction: dict[str, list[dict[str, object]]] = {}
        for event in events:
            transaction_id = str(event["transaction_id"])
            events_by_transaction.setdefault(transaction_id, []).append(event)

        self.assertEqual(len(events_by_transaction), 12)
        expected_lifecycles = {
            (
                "PAYMENT_INITIATED",
                "PAYMENT_AUTHORIZED",
                "PAYMENT_CAPTURED",
                "PAYMENT_SETTLED",
            ),
            ("PAYMENT_INITIATED", "PAYMENT_DECLINED"),
            (
                "PAYMENT_INITIATED",
                "PAYMENT_AUTHORIZED",
                "PAYMENT_CAPTURED",
                "PAYMENT_SETTLED",
                "REFUND_INITIATED",
                "PAYMENT_REFUNDED",
            ),
        }
        for transaction_events in events_by_transaction.values():
            actual_lifecycle = tuple(
                event["event_type"] for event in transaction_events
            )
            self.assertIn(actual_lifecycle, expected_lifecycles)

    def test_same_seed_and_start_time_produce_identical_events(self) -> None:
        first = generate_events(
            count=5,
            seed=42,
            scenario="mixed",
            start_time=self.start_time,
        )
        second = generate_events(
            count=5,
            seed=42,
            scenario="mixed",
            start_time=self.start_time,
        )

        self.assertEqual(first, second)

    def test_different_seeds_produce_different_events(self) -> None:
        first = generate_events(
            count=5,
            seed=42,
            scenario="mixed",
            start_time=self.start_time,
        )
        second = generate_events(
            count=5,
            seed=43,
            scenario="mixed",
            start_time=self.start_time,
        )

        self.assertNotEqual(first, second)

    def test_zero_count_returns_no_events(self) -> None:
        self.assertEqual(
            generate_events(
                count=0,
                scenario="mixed",
                start_time=self.start_time,
            ),
            [],
        )

    def test_returned_payloads_are_json_and_contract_valid(self) -> None:
        events = generate_events(
            count=5,
            seed=42,
            scenario="mixed",
            start_time=self.start_time,
        )

        decoded_events = json.loads(json.dumps(events))
        validated_events = [
            TransactionEvent.model_validate(event) for event in decoded_events
        ]
        event_ids = [event.event_id for event in validated_events]

        self.assertEqual(decoded_events, events)
        self.assertEqual(len(event_ids), len(set(event_ids)))


if __name__ == "__main__":
    unittest.main()
