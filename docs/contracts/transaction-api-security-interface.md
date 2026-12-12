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
    "correlation_id": "..."
  }
}
```

Optional field-level details may be included for validation errors. Authentication
and authorization failures must use safe messages and must not expose credentials,
token contents, stack traces, SQL, or internal hostnames. Responses and applicable
logs must carry the request correlation ID.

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
- Idempotency-key format and duplicate-key conflict behavior.
- Correlation-ID header name and invalid-header behavior.
- Transaction event pagination details.

Changes to this interface require agreement from both API and identity owners.
