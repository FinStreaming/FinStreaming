# Contributing to the FinStream Transaction API

This guide describes the expected workflow for adding or changing API
functionality in `services/transaction-api`. Follow it for new endpoints,
request/response changes, validation, error behavior, and service integration.

## 1. Confirm the contract and scope first

Before editing code:

1. Confirm the endpoint path, HTTP method, request and response schemas, status
   codes, headers, authorization permission, and error mappings with the API
   owner or relevant story.
2. Check whether the work belongs to this API foundation or a separate task.
   Authentication/token verification, durable PostgreSQL storage, outbox
   handling, and final Source Simulator integration may have separate owners.
3. Read the relevant existing contract documents:
   - [Transaction API Contract](../contracts/transaction-api-contract.md)
   - [Transaction API Security Interface](../contracts/transaction-api-security-interface.md)
4. Avoid inventing API behavior when the contract is unclear. Get agreement,
   then update the contract documentation if behavior changes.

## 2. Explore the existing implementation

The API uses a `src` layout. Start with the files related to the behavior:

- `services/transaction-api/src/finstream_api/api/v1/router.py` registers v1
  route modules.
- `services/transaction-api/src/finstream_api/api/v1/` contains versioned
  endpoint modules.
- `services/transaction-api/src/finstream_api/api/dependencies.py` provides
  shared API dependencies.
- `services/transaction-api/src/finstream_api/schemas/` contains Pydantic
  request and response models.
- `services/transaction-api/src/finstream_api/services/` contains service
  contracts, idempotency helpers, and service implementations.
- `services/transaction-api/src/finstream_api/core/errors.py` maps application
  exceptions to the shared error envelope.
- `services/transaction-api/src/finstream_api/main.py` configures the app,
  middleware, exception handlers, and routers.
- `services/transaction-api/tests/` contains API unit and integration tests.

Search for existing helpers, error mappings, route patterns, and tests before
adding new abstractions or duplicating logic.

## 3. Implement the change at the right layer

Use the established separation of responsibilities:

1. **Schemas:** Define or update Pydantic request/response models and validation
   rules. Reject unknown or malformed fields according to the API contract.
2. **Service contract:** Put application operations behind a service interface
   or existing service contract. Keep persistence and business logic out of
   route handlers.
3. **Dependencies:** Obtain services and principals through FastAPI
   dependencies so tests can replace them.
4. **Routes:** Add the endpoint to a suitable `api/v1` module and include that
   router in `api/v1/router.py`. The application already mounts v1 at
   `/api/v1`; do not repeat that prefix in endpoint modules.
5. **Authorization:** Use the agreed reusable permission dependency for
   protected operations. Never accept a principal or permission from the JSON
   body, and never weaken a fail-closed security stub to make local calls work.
6. **Errors:** Raise the specific service/domain exception and map it centrally
   in `core/errors.py`. Keep messages safe; do not return exception details,
   credentials, SQL, stack traces, or sensitive request values.
7. **Traceability:** Preserve correlation middleware behavior. Correlation IDs
   belong in the `X-Correlation-ID` response header; do not add them to
   successful resource bodies unless the contract explicitly changes.
8. **Durability:** Do not return `201 Created` unless durable acceptance has
   occurred as required by the contract. Until the durable service exists, keep
   the unconfigured implementation fail-closed and returning
   `503 PERSISTENCE_NOT_CONFIGURED`.

## 4. Add focused tests with the feature

Place tests under `services/transaction-api/tests/`, preferably in the existing
test module for that concern or a clearly named new module.

Tests should cover the behavior introduced by the change, including as
applicable:

- Valid requests and exact response model/status/header.
- Invalid payloads and the standard error envelope.
- Permission enforcement and the fail-closed behavior.
- Service calls with the expected arguments.
- Not-found versus unavailable-service behavior.
- Correlation ID propagation and sensitive-value redaction.
- OpenAPI paths, schemas, headers, and status-code documentation.

Use `app.dependency_overrides` to inject fake services or principals in route
tests. Clear overrides after each test. These overrides are test-only; never
configure a permissive fake principal or in-memory success service in the
running application.

For success responses, assert that the body matches the resource schema and
does not contain correlation or event-only fields unless approved in the
contract.

## 5. Run checks from the repository root

In PowerShell, use the repository virtual environment and set `PYTHONPATH` so
pytest can import the `src`-layout package:

```powershell
Set-Location 'D:\FinStreaming\FinStreaming'
$env:PYTHONPATH = 'services\transaction-api\src'

.\.venv\Scripts\python.exe -m pytest services\transaction-api\tests -q
.\.venv\Scripts\python.exe -m ruff check services\transaction-api
.\.venv\Scripts\python.exe -m ruff format --check services\transaction-api
git diff --check
```

Run the relevant test module first while iterating, then run the full API test
suite and all three quality checks before opening the PR. The repository's
default pytest test paths do not include `services/transaction-api/tests`, so
keep the explicit test path above.

### Fixing common check failures

- **Pytest collection/import error:** Check that `PYTHONPATH` points to
  `services\transaction-api\src`, verify the import/module name, and ensure the
  referenced symbol exists. Do not mask import failures with broad exception
  handling.
- **Test failure:** Read the first assertion/traceback and compare actual
  behavior with the agreed contract. Fix the source behavior or correct the
  test only when the test expectation is demonstrably wrong. Rerun the focused
  test, then the full API suite.
- **Ruff lint failure:** Read the rule code and suggested fix. For safe,
  mechanical fixes, run
  `.\.venv\Scripts\python.exe -m ruff check --fix <file-or-directory>`, inspect
  the diff, and rerun lint. Do not suppress a rule just to get a green result.
- **Ruff format check failure:** Run
  `.\.venv\Scripts\python.exe -m ruff format <file-or-directory>`, inspect the
  resulting diff, then rerun the format check and tests.
- **`git diff --check` failure:** Remove trailing whitespace or unintended
  conflict markers, then rerun the command.
- **Dependency installation failure:** Confirm package names and exact versions
  against the approved dependency files and package index. Change pinned
  dependencies only when required, and rerun installation and all relevant
  checks; do not copy a bot's suggested version without verifying it.

## 6. Smoke-test the application locally

Start the app from a PowerShell terminal at the repository root:

```powershell
$env:PYTHONPATH = 'services\transaction-api\src'
.\.venv\Scripts\python.exe -m uvicorn finstream_api.main:app `
  --app-dir services\transaction-api\src `
  --reload `
  --host 127.0.0.1 `
  --port 8000
```

In a second terminal or browser, check:

- `http://127.0.0.1:8000/health/live`
- `http://127.0.0.1:8000/health/ready`
- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/openapi.json`

Public health endpoints should return `200`. The docs and OpenAPI endpoints
should load and include the expected routes. Protected transaction requests
currently return `503 SECURITY_NOT_CONFIGURED` while the identity provider is
the fail-closed stub; transaction operations also return
`503 PERSISTENCE_NOT_CONFIGURED` until durable storage is configured. Those
responses are intentional and should not be worked around by enabling fake
success behavior. Stop the local server with `Ctrl+C`.

## 7. Update docs, CI, and open a PR

1. Update the API contract document whenever a client-visible request,
   response, status, header, or error behavior changes.
2. Update security-interface documentation if permission or identity interface
   behavior changes.
3. Confirm the Transaction API CI job in
   `.github/workflows/ci-python.yml` runs tests, Ruff lint, and Ruff formatting.
   If new tooling or dependencies are genuinely required, update the
   appropriate dependency file and CI cache inputs.
4. Review the final diff for unrelated edits, secrets, generated files, and
   accidental changes to shared configuration.
5. Open a focused PR with the story/task reference, behavior summary, test
   commands and results, and any known dependency or integration limitations.
6. Address review feedback, wait for required CI checks, and follow the
   repository's approval and merge process. Do not mark the task complete until
   its acceptance criteria and required PR checks are satisfied.
