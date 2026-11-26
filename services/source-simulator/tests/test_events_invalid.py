import unittest

from pydantic import ValidationError

from finstream_source_simulator.events import TransactionEvent


class TestInvalidTransactionEvent(unittest.TestCase):
    def setUp(self) -> None:
        self.payload = {
            "transaction_id": "b68e1de9-4c19-48e4-8a45-d567723ea2f0",
            "event_type": "PAYMENT_CAPTURED",
            "event_sequence": 1,
            "occurred_at": "2026-11-26T14:00:00Z",
            "amount_minor": 125000,
            "currency": "INR",
            "customer_ref": "CUST-00001",
            "merchant_ref": "MER-00001",
        }

    def test_rejects_negative_amount(self) -> None:
        with self.assertRaises(ValidationError):
            TransactionEvent.model_validate(
                {**self.payload, "amount_minor": -1}
            )

    def test_rejects_zero_event_sequence(self) -> None:
        with self.assertRaises(ValidationError):
            TransactionEvent.model_validate(
                {**self.payload, "event_sequence": 0}
            )

    def test_rejects_lowercase_currency(self) -> None:
        with self.assertRaises(ValidationError):
            TransactionEvent.model_validate(
                {**self.payload, "currency": "inr"}
            )

    def test_rejects_unknown_event_type(self) -> None:
        with self.assertRaises(ValidationError):
            TransactionEvent.model_validate(
                {**self.payload, "event_type": "PAYMENT_UNKNOWN"}
            )

    def test_rejects_timestamp_without_timezone(self) -> None:
        with self.assertRaises(ValidationError):
            TransactionEvent.model_validate(
                {**self.payload, "occurred_at": "2026-11-26T14:00:00"}
            )

    def test_rejects_non_utc_timestamp(self) -> None:
        with self.assertRaises(ValidationError):
            TransactionEvent.model_validate(
                {**self.payload, "occurred_at": "2026-11-26T14:00:00+05:30"}
            )

    def test_rejects_extra_fields(self) -> None:
        with self.assertRaises(ValidationError):
            TransactionEvent.model_validate(
                {**self.payload, "unexpected_field": "not allowed"}
            )


if __name__ == "__main__":
    unittest.main()
