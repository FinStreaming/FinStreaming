# FinStream Transaction API Contract

## Status and scope

This document describes the v1 transaction resource contract exposed by the
FinStream Transaction API. It is the API-facing contract for clients such as
the Source Simulator. Authentication and idempotency details are defined in the
[Transaction API Security Interface](./transaction-api-security-interface.md).

The API defines the transaction request and response contract, but this
foundation does not implement PostgreSQL storage, the transactional outbox, or
ledger processing.

## Base path and documentation

All transaction operations are versioned under `/api/v1`:

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/transactions` | Initiate a transaction |
| `GET` | `/api/v1/transactions/{transaction_id}` | Retrieve a transaction resource |

OpenAPI is available at `/openapi.json`; interactive documentation is available
at `/docs` and `/redoc`.

## Create request

`POST /api/v1/transactions` accepts a JSON `CreateTransactionRequest`:

```json
{
  "amount_minor": 125000,
  "currency": "INR",
  "customer_ref": "CUST-00001",
  "merchant_ref": "MER-00001"
}
```

| Field | Type | Requirement |
| --- | --- | --- |
| `amount_minor` | integer | Strict integer greater than zero; decimal numbers, strings, and booleans are rejected. |
| `currency` | string | Exactly three uppercase ASCII letters. A shared currency allowlist is not yet integrated. |
| `customer_ref` | string | Synthetic customer reference. |
| `merchant_ref` | string | Synthetic merchant reference. |

Unknown request fields are rejected. Request validation failures return
`422 VALIDATION_ERROR` in the standard FinStream error envelope.

## Transaction resource response

Both successful transaction operations return the same resource shape:

```json
{
  "transaction_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "CREATED",
  "amount_minor": 125000,
  "currency": "INR",
  "customer_ref": "CUST-00001",
  "merchant_ref": "MER-00001",
  "created_at": "2026-12-16T10:30:00Z",
  "updated_at": "2026-12-16T10:30:00Z"
}
```

- `transaction_id` is a server-generated UUID.
- `status` is a `TransactionStatus`; a newly persisted transaction starts as
  `CREATED`.
- `amount_minor`, `currency`, `customer_ref`, and `merchant_ref` describe the
  accepted transaction.
- `created_at` and `updated_at` are timezone-aware UTC timestamps.
- Unknown response fields are rejected by the response schema.
- Successful response bodies do not contain a correlation ID or event-only
  fields such as `event_id`, `event_type`, `event_sequence`, `occurred_at`,
  `schema_version`, or `source_system`.

The status values currently defined by the API are `CREATED`, `PENDING`,
`CANCELLED`, `AUTHORIZED`, `DECLINED`, `FAILED`, `EXPIRED`, `CAPTURED`,
`VOIDED`, `SETTLEMENT_PENDING`, `REFUND_PENDING`, `SETTLED`,
`SETTLEMENT_FAILED`, `PARTIALLY_REFUNDED`, `REFUNDED`, and `CHARGEBACK_OPEN`.

## Create operation

`POST /api/v1/transactions` requires:

- `Idempotency-Key`: a canonical, hyphenated UUID version 4. Missing or invalid
  values return HTTP `400` with `IDEMPOTENCY_KEY_REQUIRED` or
  `INVALID_IDEMPOTENCY_KEY`.
- `transactions:write` permission, supplied by the agreed identity dependency.
- A valid `CreateTransactionRequest` body.

On durable acceptance, the endpoint returns `201 Created`, the transaction
resource body, and:

```text
Location: /api/v1/transactions/{transaction_id}
X-Correlation-ID: {effective-request-correlation-uuid}
```

The `201` response is valid only after the transaction and its corresponding
outbox record are durably committed. Until a durable transaction service is
configured, the endpoint must fail with HTTP `503
PERSISTENCE_NOT_CONFIGURED`; it must not simulate durable acceptance. While the
identity dependency remains unconfigured, protected requests instead fail
closed with `503 SECURITY_NOT_CONFIGURED`.

Idempotency scope, request fingerprinting, retry behavior, and conflict
responses are specified in the
[Transaction API Security Interface](./transaction-api-security-interface.md).

## Retrieve operation

`GET /api/v1/transactions/{transaction_id}` requires the
`transactions:read` permission and a UUID transaction ID.

- A found transaction returns `200 OK` with the transaction resource response.
- A configured store that confirms the transaction does not exist returns
  `404 TRANSACTION_NOT_FOUND`.
- If the store is unavailable or not configured, return
  `503 PERSISTENCE_NOT_CONFIGURED`; do not report the transaction as absent.

## Correlation and errors

The request/response correlation behavior and shared error envelope are
specified in the
[Transaction API Security Interface](./transaction-api-security-interface.md).
In short, responses carry the effective ID in `X-Correlation-ID`; successful
resource bodies omit it. Error bodies use the FinStream envelope with `code`,
safe `message`, `correlation_id`, and `details` (an array, including `[]` when
there are no safe details).

## Local verification

From the repository root, run:

```powershell
$env:PYTHONPATH = "services\transaction-api\src"
.\.venv\Scripts\python.exe -m pytest services\transaction-api\tests -q
.\.venv\Scripts\python.exe -m ruff check services\transaction-api
.\.venv\Scripts\python.exe -m ruff format --check services\transaction-api
```
