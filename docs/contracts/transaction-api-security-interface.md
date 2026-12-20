# Transaction API Security Interface

## Status and scope

This document defines the shared interface between the transaction API and
identity/authorization implementation. It does not select a token-verification
mechanism or implement authentication. Those decisions must be recorded in an
approved ADR before the identity implementation is considered complete.

The interface supports independent API and identity development. The API may
override the dependency in tests; the shared stub must never authorize a request
by default.

## Principal

An authenticated request is represented by a `Principal` with:

| Field | Type | Meaning |
| --- | --- | --- |
| `subject` | `str` | Unique identity subject |
| `roles` | `frozenset[str]` | Roles assigned to the subject |
| `permissions` | `frozenset[str]` | Effective permissions granted to the subject |

The principal is request-scoped identity context, not a client-supplied request
body.

## Authorization dependency

Protected FastAPI operations use the reusable dependency factory:

```python
principal: Principal = Depends(require_permissions("transactions:write"))
```

The shared import is:

```python
from finstream_api.security import Principal, require_permissions
```

The transaction API uses these permissions:

| Operation | Required permission |
| --- | --- |
| Create a transaction | `transactions:write` |
| Retrieve a transaction | `transactions:read` |
| Retrieve a transaction event timeline | `transactions:read` |

Health and readiness endpoints are public. The mapping from human roles to
these permissions is not defined by this interface and must be approved
separately.

## Authentication and authorization behavior

- Bearer-token authentication is the agreed API authentication style.
- Missing or invalid credentials return HTTP `401`.
- An authenticated principal without the required permission returns HTTP `403`.
- The token-verification mechanism and role-to-permission mapping are not
  specified here; record and approve those decisions in an ADR.
- Never log bearer tokens or expose them in errors.

## Error and traceability contract

API errors use the FinStream error envelope:

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "The request is not permitted.",
    "correlation_id": "...",
    "details": []
  }
}
```

The `details` field is always present as an array; use an empty array when there
are no safe, field-level details. Authentication and authorization failures must
use safe messages and must not expose credentials, token contents, stack traces,
SQL, or internal hostnames. Responses and applicable logs must carry the request
correlation ID.

## Correlation and exception-handling behavior

**Status: Approved.**

The following requirements make correlation behavior consistent across
successful responses, validation failures, authorization failures, and
unexpected errors.

### Correlation ID

- The request header is `X-Correlation-ID`.
- A supplied value must be a canonical, hyphenated UUID version 4.
- Uppercase and lowercase hexadecimal characters are accepted. The API
  normalizes accepted values to lowercase internally.
- Braces, URN prefixes, unhyphenated values, UUID versions other than 4, and
  values with leading or trailing whitespace are rejected. The API does not
  trim or otherwise repair supplied values.
- If the header is absent, the API generates a UUID version 4.
- Every response includes the effective ID in its `X-Correlation-ID` header.
  For a valid supplied ID, the effective ID is the normalized value.
- An invalid supplied value returns HTTP `400` with error code
  `INVALID_CORRELATION_ID`. The invalid value is never echoed in the response
  or logs; a newly generated UUID version 4 is used as the response correlation
  ID in both the error envelope and response header.
- The effective ID is available to request handlers and error handlers for
  logging and error construction.

### Error responses

Errors use the existing FinStream envelope:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request is invalid.",
    "correlation_id": "22222222-2222-4222-8222-222222222222"
  }
}
```

Approved mappings:

| Condition | HTTP status | Error code | Message guidance |
| --- | --- | --- | --- |
| Invalid correlation ID | `400` | `INVALID_CORRELATION_ID` | State the required format without echoing the supplied value. |
| Request validation failure | `422` | `VALIDATION_ERROR` | Use a safe, stable message; details must not expose sensitive input. |
| Missing or invalid authentication | `401` | `UNAUTHENTICATED` | Do not reveal token-validation details. |
| Insufficient permission | `403` | `FORBIDDEN` | Use a safe, stable message. |
| Security dependency not configured | `503` | `SECURITY_NOT_CONFIGURED` | Use the safe message defined by the shared security stub. |
| Transaction not found after successful lookup | `404` | `TRANSACTION_NOT_FOUND` | Use a safe, stable message. |
| Transaction persistence not configured or unavailable | `503` | `PERSISTENCE_NOT_CONFIGURED` | Do not report a successful write or claim a transaction is absent. |
| Missing idempotency key | `400` | `IDEMPOTENCY_KEY_REQUIRED` | State that the header is required. |
| Invalid idempotency key | `400` | `INVALID_IDEMPOTENCY_KEY` | State the required UUID v4 format without echoing the supplied value. |
| Idempotency key reused with a different request | `409` | `IDEMPOTENCY_KEY_REUSED` | Explain that the key was used for a different command. |
| Identical request is still processing | `409` | `IDEMPOTENCY_REQUEST_IN_PROGRESS` | Explain that the matching command is in progress. |
| Unexpected application error | `500` | `INTERNAL_SERVER_ERROR` | Return a generic message; keep stack traces and internal details out of the response. |

Every error response includes the effective correlation ID in both the error
envelope and `X-Correlation-ID` response header. Successful response bodies do
not include the correlation ID. Applicable structured logs may include the
effective ID, but must not include bearer tokens, credentials, or sensitive
request values.

### Test expectations

- Missing `X-Correlation-ID` produces a server-generated UUID version 4.
- A valid supplied UUID version 4 is normalized and returned in the response
  header.
- An invalid supplied value returns the controlled `400` envelope and is not
  echoed; the response carries a separate generated correlation ID.
- Validation and authorization errors use the standard envelope and carry the
  effective correlation ID.
- Unexpected errors return a safe `500` response without exception details.

## Idempotency behavior

**Status: Approved.**

- Transaction creation requires an `Idempotency-Key` header containing a
  canonical, hyphenated UUID version 4. Uppercase and lowercase hexadecimal
  characters are accepted; the value is normalized to lowercase. Other UUID
  versions, braces, URN prefixes, unhyphenated forms, and surrounding whitespace
  are rejected without trimming.
- The idempotency scope is the authenticated `Principal.subject`, HTTP method,
  API operation, and normalized idempotency key. For creation, the method and
  operation are `POST` and `/api/v1/transactions`.
- The request fingerprint is computed from the validated
  `CreateTransactionRequest`, using all defined fields and defaults, sorted JSON
  keys, compact separators, UTF-8, `ensure_ascii=False`, and SHA-256. The
  idempotency key, correlation ID, credentials, and server-generated values are
  excluded. This canonicalization is the v1 convention and must be reviewed if
  the command schema changes.
- A new valid command returns `201 Created` only after its transaction and
  corresponding outbox record are durably committed.
- An identical completed retry replays the original business result and status.
  The response uses the retry's current `X-Correlation-ID`.
- Reusing a scoped key with a different fingerprint returns `409
  IDEMPOTENCY_KEY_REUSED`. An identical command whose first attempt is still
  processing returns `409 IDEMPOTENCY_REQUEST_IN_PROGRESS`.
- Authentication, authorization, and request-validation failures do not reserve
  an idempotency key. Persistence failures must not be reported as successful.
- Idempotency reservation, transaction persistence, and outbox persistence must
  be atomic in the PostgreSQL implementation. If commit outcome is uncertain, a
  key must not be released in a way that permits a duplicate transaction.
- Durable idempotency storage and transaction/outbox atomicity are implemented
  with the later PostgreSQL operational-data task; the API foundation defines
  the interface and tests behavior using mocks.

## Shared stub behavior

`finstream_api.security.dependencies.require_permissions` is a FastAPI-compatible
dependency factory. Until the identity implementation replaces the stub, invoking
the returned dependency raises `SecurityNotConfiguredError`. The API integration
must map this exception to a safe `503` error response. It must not be treated as
an authenticated principal or silently allow access.

API tests may override the returned dependency with a mocked `Principal` using
FastAPI's `app.dependency_overrides`. The identity implementation is responsible
for replacing the stub and testing the agreed `401` and `403` behavior.

## Decisions not defined by this interface

- Bearer-token format, issuer, signature/claim validation, and key management.
- Mapping human roles to `transactions:read` and `transactions:write`.
- Transaction event pagination details.

Changes to this interface require agreement from both API and identity owners.
