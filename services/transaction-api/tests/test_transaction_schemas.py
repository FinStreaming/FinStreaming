import pytest
from pydantic import ValidationError

from finstream_api.schemas.transactions import CreateTransactionRequest

VALID_REQUEST = {
    "amount_minor": 125000,
    "currency": "INR",
    "customer_ref": "CUST-00001",
    "merchant_ref": "MER-00001",
}


def test_accepts_valid_transaction_request():
    request = CreateTransactionRequest.model_validate(VALID_REQUEST)

    assert request.amount_minor == 125000
    assert request.currency == "INR"
    assert request.customer_ref == "CUST-00001"
    assert request.merchant_ref == "MER-00001"


@pytest.mark.parametrize("amount", [0, -1, 125000.0, "125000", True])
def test_rejects_invalid_amount(amount):
    with pytest.raises(ValidationError):
        CreateTransactionRequest.model_validate({**VALID_REQUEST, "amount_minor": amount})


@pytest.mark.parametrize(
    "currency",
    ["IN", "INR1", "inr", "123", "", "INR ", " INR", "INR\n", "INR\t", "US", "USDD"],
)
def test_rejects_invalid_currency_format(currency):
    with pytest.raises(ValidationError):
        CreateTransactionRequest.model_validate({**VALID_REQUEST, "currency": currency})


def test_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        CreateTransactionRequest.model_validate(
            {**VALID_REQUEST, "unexpected_field": "not allowed"}
        )
