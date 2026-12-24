# ADR-014: Initial Development Authentication and API Authorization

## Status

**Approved**

## Decision scope

- **System:** FinStream Transaction API
- **Environment:** Local development, testing, and non-production portfolio
  environment
- **Production:** This decision does not approve the development issuer or key
  arrangement for production. Production identity-provider integration requires
  a separate architecture decision.
- **Approval authority:** FinStream Project Owner

## Context

The Transaction API needs a reusable authentication and authorization boundary
that can be implemented independently of transaction routes and replaced or
extended for a future production identity provider. The API and identity
workstreams share the `Principal(subject, roles, permissions)` model and the
`require_permissions(*permissions)` FastAPI dependency interface.

The API must distinguish unauthenticated requests from authenticated requests
that lack permission, fail closed when security is not configured, and avoid
exposing authentication credentials or verification details.

## Decision

### Authentication profile

The initial non-production authentication mechanism is a signed JWT bearer
token with this profile:

| Property | Approved value |
| --- | --- |
| Issuer (`iss`) | `finstream-dev` |
| Audience (`aud`) | `finstream-transaction-api` |
| Signing algorithm | `RS256` only |
| Signing key | RSA private key, minimum 2048 bits |
| Verification key | Corresponding public key configured independently of API source code |
| Key identifier | Required `kid` JWT header |
| Access-token lifetime | 15 minutes maximum |
| Clock skew | 60 seconds maximum |
| Required claims | `iss`, `aud`, `sub`, `iat`, `nbf`, `exp`, `jti`, and `roles` |

The API validates the signature, algorithm, issuer, audience, key identifier,
required claims, validity period, and recognized roles. Keys are selected by
`kid`. Public-key rotation uses a controlled overlap period in which the API
can verify tokens with both the retiring and replacement public keys. Private
signing keys must remain outside the repository and must never be logged.
Unknown key identifiers, unsupported algorithms, missing required claims, and
unrecognized roles fail authentication.

Token-provided permissions do not grant access. The API derives effective
permissions exclusively from its server-side role-to-permission policy. The
`jti` claim is required; token revocation and replay prevention are not
established by this decision.

### Initial role-to-permission mapping

| Role | `transactions:read` | `transactions:write` |
| --- | --- | --- |
| Administrator | Yes | Yes |
| Developer | Yes | Yes, development/test only |
| Data Engineer | Yes | No |
| Risk Analyst | Yes | No |
| Finance Analyst | Yes | No |
| Read-only Viewer | Yes | No |

The Developer role must not grant write permission in a production deployment.
This mapping applies only to the transaction API endpoints in the current
scope; additional capabilities require separate permission design and review.

### Application security interface

The security boundary exposes:

```python
Principal(subject, roles, permissions)
require_permissions(*permissions)
```

The Principal represents the authenticated subject and its effective
server-derived roles and permissions. Route handlers consume the Principal and
must not parse tokens, verify signatures, or manage keys. Authorization requires
all permissions requested by a dependency. Declaring no permissions is a
programming/configuration error.

### Endpoint authorization

| Endpoint | Access |
| --- | --- |
| `POST /api/v1/transactions` | `transactions:write` |
| `GET /api/v1/transactions/{transaction_id}` | `transactions:read` |
| `GET /api/v1/transactions/{transaction_id}/events` when implemented | `transactions:read` |
| Health liveness and readiness endpoints | Public; responses must not expose sensitive information |

### Error and information-handling behavior

- Missing or invalid authentication returns HTTP `401` with the standard
  `UNAUTHENTICATED` API error.
- An authenticated subject missing a required permission receives HTTP `403`
  with the standard `FORBIDDEN` API error.
- Security that is absent or not safely configured fails closed with the
  existing `503 SECURITY_NOT_CONFIGURED` behavior.
- Authentication and authorization errors use safe messages and the common
  FinStream error envelope, including the effective correlation ID.
- Bearer tokens, token contents, private signing keys, and detailed
  verification diagnostics must not appear in logs or API responses.

## Consequences

- The API can verify local/non-production tokens without coupling route code to
  JWT parsing or key management.
- The verifier must support public keys identified by `kid` and a controlled
  overlap during key rotation.
- Non-production key provisioning must be handled outside source control.
- Developer write access must be environment-aware and must not be enabled in
  production.
- Production issuer, key-discovery/rotation integration, and identity-provider
  behavior remain undecided and require a separate ADR.

## Implementation ownership

- **Developer B:** Token verification, Principal construction, and
  role-to-permission resolution.
- **Developer A:** Route-level permission dependencies and idempotency scoping
  using `Principal.subject`.
- Both workstreams preserve the shared security interface and coordinate
  changes to shared documentation and application configuration.

## Verification expectations

Automated tests must cover valid and invalid JWTs, required claims, issuer,
audience, algorithm and `kid` validation, recognized roles, role-derived
permissions, environment restrictions for Developer write access, `401` and
`403` behavior, fail-closed configuration, public health endpoints, safe error
responses, correlation propagation, and credential redaction.
