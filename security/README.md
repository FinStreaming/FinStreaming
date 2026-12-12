# Security and Container CI

The [security workflow](../.github/workflows/ci-security-build.yml) runs on
pull requests targeting `main`, pushes to `main`, and manual dispatches. It
checks repository history, Python dependencies, and the Source Simulator image.
It builds the image for validation only; it does not publish it.

## Automated checks

| Check | What it does | Failure condition |
| --- | --- | --- |
| Secret Scan | Gitleaks v8.30.1 scans the full Git history with redacted output. | A potential secret is detected or the scan cannot complete. |
| Dependency Audit | pip-audit 2.10.1 audits `requirements-dev.txt`, including root and Source Simulator requirements. | The audit finds a known vulnerability or cannot complete. |
| Container Build and Scan | Builds the Source Simulator image, then Trivy v0.77.0 scans OS and library vulnerabilities. | The build fails or Trivy finds a fixable High or Critical vulnerability. Unfixed vulnerabilities are ignored. |

The workflow adds a summary to each job. Dependency and Trivy JSON reports are
uploaded as artifacts. For same-repository pull requests, the workflow creates
or updates one PR conversation comment with the scan results. Fork pull
requests still run the checks, but skip that write-permission comment job.

The [Dependabot configuration](../.github/dependabot.yml) checks Python
requirements, GitHub Actions, and the Source Simulator Dockerfile weekly.

## Run equivalent checks locally

From the repository root:

```powershell
# Install and audit the pinned Python dependencies.
python -m pip install pip-audit==2.10.1
python -m pip_audit -r requirements-dev.txt --strict

# Build the Source Simulator image without publishing it.
docker build --pull --tag finstream/source-simulator:local `
  --file services/source-simulator/Dockerfile services/source-simulator

# Run a small generation smoke test.
docker run --rm finstream/source-simulator:local `
  --count 1 --seed 42 --scenario declined

# Scan the local image with the same Trivy policy as CI.
trivy image --exit-code 1 --ignore-unfixed --vuln-type os,library `
  --severity CRITICAL,HIGH finstream/source-simulator:local
```

If Gitleaks v8.30.1 is installed locally, run this from the repository root:

```powershell
gitleaks git --redact .
```

## Responding to findings

- **Potential secret:** Immediately revoke or rotate the credential with its
  provider. Then remove it from source and address exposed Git history. Do not
  copy secret values into PR comments, logs, or this repository.
- **Python or image vulnerability:** Upgrade the affected dependency or base
  image to a fixed version, rebuild, and rerun the checks. Record any accepted
  exception with its advisory, rationale, owner, and review date.
- **Scanner or build error:** Treat it as a failed check, inspect its job log,
  and fix the configuration or environment rather than suppressing the error.

## Validation snapshot

| Scenario | Result | Evidence |
| --- | --- | --- |
| Trivy blocked an image with 16 High-severity findings. | Failed as expected | [Run 48959257023](https://github.com/FinStreaming/FinStreaming/actions/runs/48959257023) |
| Checks passed after updating Debian packages and the Trivy CLI. | Passed | [Run 48959842081](https://github.com/FinStreaming/FinStreaming/actions/runs/48959842081) |
| Deliberately failing unit-test verification. | Pending | See the [CI validation log](./ci-validation-log.md). |

The [CI validation log](./ci-validation-log.md) contains the detailed run
records and the steps for completing the pending verification.

Workflow results are reported as PR checks. Whether they block merging depends
on the repository's branch protection settings; see the project lead for the
current policy and any plan-related limitation.
