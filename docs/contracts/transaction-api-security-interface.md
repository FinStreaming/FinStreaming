# Transaction API Security Interface

## Status and scope

This document defines the shared interface between the transaction API and
identity/authorization implementation. The initial non-production
authentication profile and role-to-permission mapping are approved in
[ADR-014](../architecture/ADR-014-initial-development-authentication-and-api-authorization.md).
The implementation must preserve this interface while keeping token
verification and key management outside route handlers.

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

Health and readiness endpoints are public. The approved initial mapping from
roles to effective permissions is defined in the security profile below and
ADR-014.

## Authentication and authorization behavior

- Bearer-token authentication is the agreed API authentication style.
- Missing or invalid credentials return HTTP `401`.
- An authenticated principal without the required permission returns HTTP `403`.
- Authorization requires all permissions requested by
  `require_permissions(*permissions)`. Declaring no permissions is a
  programming/configuration error.
- Effective permissions are derived by the server from recognized roles.
  Token-provided permissions must not override server policy.
- Security that is not safely configured fails closed with
  `503 SECURITY_NOT_CONFIGURED`.
- Never log bearer tokens or expose them in errors.

## Approved non-production security profile

**Status: Approved for local development, testing, and non-production only.**
See [ADR-014](../architecture/ADR-014-initial-development-authentication-and-api-authorization.md)
for the full decision and scope. This profile is not approved for production.

The API accepts signed JWT bearer tokens with the following profile:

| Property | Approved value |
| --- | --- |
| Issuer (`iss`) | `finstream-dev` |
| Audience (`aud`) | `finstream-transaction-api` |
| Algorithm | `RS256` only |
| Signing key | RSA private key, minimum 2048 bits |
| Verification key | Corresponding public key configured independently of API source code |
| Key identifier | Required `kid` header |
| Maximum access-token lifetime | 15 minutes |
| Maximum clock skew | 60 seconds |
| Required claims | `iss`, `aud`, `sub`, `iat`, `nbf`, `exp`, `jti`, and `roles` |

The verifier validates the signature, algorithm, issuer, audience, `kid`,
required claims, time validity, and recognized roles. Key selection is by
`kid`; key rotation requires a controlled overlap period during which old and
new public verification keys are available. Private signing keys remain outside
the repository and must never be logged. Unknown roles fail authentication.
The `jti` claim is required; revocation and replay prevention are not specified
by the initial decision.

### Initial role-to-permission mapping

| Role | `transactions:read` | `transactions:write` |
| --- | --- | --- |
| Administrator | Yes | Yes |
| Developer | Yes | Yes, development/test only |
| Data Engineer | Yes | No |
| Risk Analyst | Yes | No |
| Finance Analyst | Yes | No |
| Read-only Viewer | Yes | No |

The Developer role must not grant write permission in production. This mapping
applies only to the transaction API endpoints in the current scope. Additional
product capabilities require separate permission design and review.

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
    "correlation_id": "22222222-2222-4222-8222-222222222222",
    "details": []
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

## Verifier configuration and dependency injection

The API reads `FINSTREAM_AUTH_PUBLIC_KEYS_DIR` as the directory containing the
JWT public verification keys. Each `*.pem` file must contain an RSA public key
of at least 2048 bits. The filename stem is the required JWT `kid`; for example,
`dev-key-2026-01.pem` is selected by a token with `kid` equal to
`dev-key-2026-01`. Multiple public keys may be present during a controlled
rotation overlap. Signing private keys are not used by the API and must remain
outside the repository and public-key directory.
See the [local JWT key guide](../development/transaction-api-local-jwt-keys.md)
for the development file layout, generation method, and configuration check.

The application loads a configured verifier into application state and exposes
it through a replaceable FastAPI dependency. If the verifier is absent or its
configuration cannot be loaded, protected operations fail closed with
`503 SECURITY_NOT_CONFIGURED`; they are never treated as anonymous or
implicitly authorized. The development verifier is disabled in production.

Tests may override the verifier dependency with a mock, or override the
permission dependency with a test `Principal` when testing API behavior
independently of authentication. Authentication tests must exercise the
verifier dependency and confirm the agreed `401` and `403` behavior.

## Decisions not defined by this interface

- Production identity-provider integration and production token/key configuration
  (a separate ADR is required).
- Transaction event pagination details.

Changes to this interface require agreement from both API and identity owners.
