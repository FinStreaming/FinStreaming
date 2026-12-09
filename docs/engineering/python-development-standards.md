# Python Development Standards

## Supported Python version

FinStream Python development and new CI workflows use Python 3.12. The root
`pyproject.toml` declares the supported version range and centralizes Ruff,
formatting, and pytest configuration.

## Dependency ownership

| File | Responsibility |
|---|---|
| `requirements.txt` | Existing shared development/review tools, including Ruff and Bandit |
| `requirements-dev.txt` | Shared local and CI development/test dependencies |
| `services/source-simulator/requirements.txt` | Source Simulator runtime dependencies |

Install the root development requirements to get the shared tools, test
dependencies, and Source Simulator runtime dependency. The simulator-specific
requirements file contains runtime packages only; do not add pytest, pytest-cov,
or coverage there. The Source Simulator Docker build should install only its
service-specific requirements file.

Exact direct dependency pins provide a consistent baseline. They do not lock
all transitive dependencies; a hash-locked requirements file may be introduced
as a separate dependency-management improvement.

## Create a local environment

From the repository root, create and activate a virtual environment:

```bash
python -m venv .venv
```

Activation commands vary by shell:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# Git Bash on Windows
source .venv/Scripts/activate

# macOS or Linux
source .venv/bin/activate
```

Install the development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

## Run code quality checks

The initial Ruff gate covers the Source Simulator only. Existing PR-review
Python source has known legacy Ruff findings and is intentionally not linted or
formatted by this workflow; track its cleanup separately.

```bash
python -m ruff check services/source-simulator
python -m ruff format --check services/source-simulator
```

`ruff format --check` verifies formatting without modifying files. To apply
Ruff formatting locally, run:

```bash
python -m ruff format services/source-simulator
```

## Run tests and coverage

The Source Simulator uses a `src` layout. Set `PYTHONPATH` so Python can import
its package.

Git Bash:

```bash
PYTHONPATH=services/source-simulator/src python -m pytest \
  services/source-simulator/tests \
  --cov=finstream_source_simulator \
  --cov-report=term-missing \
  --cov-report=xml:coverage.xml
```

Windows PowerShell:

```powershell
$env:PYTHONPATH = "services/source-simulator/src"
python -m pytest services/source-simulator/tests `
  --cov=finstream_source_simulator `
  --cov-report=term-missing `
  --cov-report=xml:coverage.xml
```

Run the existing PR-review test suite separately:

```bash
python -m pytest tests/pr_review
```

To run both suites in one local invocation:

```bash
PYTHONPATH=services/source-simulator/src python -m pytest \
  services/source-simulator/tests \
  tests/pr_review \
  --cov=finstream_source_simulator \
  --cov-report=term-missing \
  --cov-report=xml:coverage.xml
```

The XML report is written to `coverage.xml`; CI uploads it as the
`source-simulator-coverage` artifact. No minimum coverage threshold is currently
enforced. Static type checking is not configured because the project has not
selected a type checker.

## Python CI workflow

The `Python CI` workflow is defined in
`.github/workflows/ci-python.yml`. It runs for pull requests targeting `main`,
pushes to `main`, and manual dispatch. The workflow has read-only repository
permissions and two independent jobs:

- **Source Simulator** runs Ruff linting, formatting validation, simulator
  tests, and coverage reporting.
- **PR Review Tests** runs `tests/pr_review` separately so its result is visible
  independently.

Both jobs install from `requirements-dev.txt` and use Python 3.12. A failure in
either job fails the workflow. The exact required status-check names should be
confirmed from the first GitHub Actions run before configuring branch
protection.

## Adding a Python service

Keep runtime dependencies in that service's own requirements file. Add or
update the service's CI test and quality commands to use the shared root
`pyproject.toml` standards. Keep independent service test results visible as
separate CI jobs. Do not add a service's runtime dependencies to
`requirements-dev.txt` unless shared development tooling actually needs them.

Security scanning, container scanning, Docker build validation, and branch
protection are managed by separate workstreams and are not configured by this
Python workflow.
