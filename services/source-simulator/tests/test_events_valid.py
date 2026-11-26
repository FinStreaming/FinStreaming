import unittest
from uuid import UUID

from finstream_source_simulator.events import TransactionEvent


class TestValidTransactionEvent(unittest.TestCase):
    def test_accepts_valid_event_and_applies_defaults(self) -> None:
        event = TransactionEvent.model_validate(
            {
                "transaction_id": "b68e1de9-4c19-48e4-8a45-d567723ea2f0",
                "event_type": "PAYMENT_CAPTURED",
                "event_sequence": 1,
                "occurred_at": "2026-11-26T14:00:00Z",
                "amount_minor": 125000,
                "currency": "INR",
                "customer_ref": "CUST-00001",
                "merchant_ref": "MER-00001",
            }
        )

        self.assertIsInstance(event.event_id, UUID)
        self.assertEqual(event.event_type.value, "PAYMENT_CAPTURED")
        self.assertEqual(event.source_system, "payment-simulator")
        self.assertEqual(event.schema_version, 1)
        self.assertIsNone(event.correlation_id)
        self.assertIsNone(event.idempotency_key)


if __name__ == "__main__":
    unittest.main()
