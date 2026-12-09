import unittest
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from finstream_source_simulator.events import EventType, TransactionEvent
from finstream_source_simulator.lifecycle import (
    LifecycleScenario,
    build_lifecycle,
    validate_lifecycle,
)


class TestLifecycleBuilder(unittest.TestCase):
    def setUp(self) -> None:
        self.start_time = datetime(2026, 11, 26, 14, 0, tzinfo=timezone.utc)
        self.transaction_id = UUID("b68e1de9-4c19-48e4-8a45-d567723ea2f0")

    def _build(self, scenario: LifecycleScenario) -> list[TransactionEvent]:
        return build_lifecycle(
            scenario,
            transaction_id=self.transaction_id,
            amount_minor=125000,
            currency="INR",
            customer_ref="CUST-00001",
            merchant_ref="MER-00001",
            start_time=self.start_time,
        )

    def _assert_valid_lifecycle(
        self,
        scenario: LifecycleScenario,
        expected_types: tuple[EventType, ...],
    ) -> list[TransactionEvent]:
        events = self._build(scenario)

        self.assertEqual(
            tuple(event.event_type for event in events),
            expected_types,
        )
        self.assertEqual(
            [event.event_sequence for event in events],
            list(range(1, len(events) + 1)),
        )
        self.assertTrue(
            all(event.transaction_id == self.transaction_id for event in events)
        )
        self.assertEqual(
            len({event.event_id for event in events}),
            len(events),
        )
        self.assertTrue(
            all(event.idempotency_key is not None for event in events)
        )
        self.assertEqual(
            len({event.idempotency_key for event in events}),
            len(events),
        )
        self.assertEqual(
            len({event.correlation_id for event in events}),
            1,
        )
        self.assertTrue(
            all(event.occurred_at.utcoffset() == timedelta(0) for event in events)
        )
        self.assertEqual(
            [event.occurred_at for event in events],
            [
                self.start_time + timedelta(seconds=sequence)
                for sequence in range(len(events))
            ],
        )
        return events

    def test_builds_successful_payment_lifecycle(self) -> None:
        self._assert_valid_lifecycle(
            "successful_payment",
            (
                EventType.PAYMENT_INITIATED,
                EventType.PAYMENT_AUTHORIZED,
                EventType.PAYMENT_CAPTURED,
                EventType.PAYMENT_SETTLED,
            ),
        )

    def test_builds_declined_payment_lifecycle(self) -> None:
        self._assert_valid_lifecycle(
            "declined_payment",
            (
                EventType.PAYMENT_INITIATED,
                EventType.PAYMENT_DECLINED,
            ),
        )

    def test_builds_refunded_payment_lifecycle(self) -> None:
        self._assert_valid_lifecycle(
            "refunded_payment",
            (
                EventType.PAYMENT_INITIATED,
                EventType.PAYMENT_AUTHORIZED,
                EventType.PAYMENT_CAPTURED,
                EventType.PAYMENT_SETTLED,
                EventType.REFUND_INITIATED,
                EventType.PAYMENT_REFUNDED,
            ),
        )

    def test_rejects_empty_lifecycle(self) -> None:
        with self.assertRaisesRegex(ValueError, "cannot be empty"):
            validate_lifecycle([], "successful_payment")

    def test_rejects_events_for_the_wrong_scenario(self) -> None:
        events = self._build("declined_payment")

        with self.assertRaisesRegex(ValueError, "do not match"):
            validate_lifecycle(events, "successful_payment")

    def test_rejects_nonconsecutive_event_sequences(self) -> None:
        events = self._build("declined_payment")
        events[1] = events[1].model_copy(update={"event_sequence": 3})

        with self.assertRaisesRegex(ValueError, "sequences"):
            validate_lifecycle(events, "declined_payment")

    def test_rejects_different_transaction_ids(self) -> None:
        events = self._build("successful_payment")
        events[1] = events[1].model_copy(update={"transaction_id": uuid4()})

        with self.assertRaisesRegex(ValueError, "same transaction_id"):
            validate_lifecycle(events, "successful_payment")

    def test_rejects_duplicate_event_ids(self) -> None:
        events = self._build("successful_payment")
        events[1] = events[1].model_copy(
            update={"event_id": events[0].event_id}
        )

        with self.assertRaisesRegex(ValueError, "unique event_id"):
            validate_lifecycle(events, "successful_payment")

    def test_rejects_equal_timestamps(self) -> None:
        events = self._build("successful_payment")
        events[1] = events[1].model_copy(
            update={"occurred_at": events[0].occurred_at}
        )

        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            validate_lifecycle(events, "successful_payment")

    def test_rejects_backwards_timestamps(self) -> None:
        events = self._build("successful_payment")
        events[1] = events[1].model_copy(
            update={
                "occurred_at": self.start_time - timedelta(seconds=1)
            }
        )

        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            validate_lifecycle(events, "successful_payment")

    def test_rejects_non_utc_event_timestamp(self) -> None:
        events = self._build("successful_payment")
        non_utc_time = datetime(
            2026,
            11,
            26,
            19,
            30,
            tzinfo=timezone(timedelta(hours=5, minutes=30)),
        )
        events[1] = events[1].model_copy(
            update={"occurred_at": non_utc_time}
        )

        with self.assertRaisesRegex(ValueError, "must be in UTC"):
            validate_lifecycle(events, "successful_payment")


if __name__ == "__main__":
    unittest.main()