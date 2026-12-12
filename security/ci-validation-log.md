# CI Validation Log

Use this log to record CI evidence. For each run, include the date, PR or
commit, check being verified, expected and actual outcomes, any remediation,
and a link to the workflow run.

## Recorded runs

| Date (UTC) | Commit | Scenario | Expected / actual result | Workflow run |
| --- | --- | --- | --- | --- |
| 2026-12-12 | `922ba1c` | Trivy scanned the image and found 16 High-severity Debian package findings with fixes available. This was a real vulnerability finding, not an intentionally injected failure. | Expected: container gate fails on High findings. Actual: failed. | [Run 48959257023](https://github.com/FinStreaming/FinStreaming/actions/runs/48959257023) |
| 2026-12-12 | `745cbad` | Full CI after updating Debian packages and the Trivy CLI version. | Expected: checks pass when no policy-level findings remain. Actual: Secret Scan, Dependency Audit, Container Build and Scan, PR Security Report, and Python checks passed. | [Run 48959842081](https://github.com/FinStreaming/FinStreaming/actions/runs/48959842081) |

## Pending verification

| Scenario | Expected result | Actual result | Workflow run |
| --- | --- | --- | --- |
| Temporarily introduce a harmless failing unit test in a disposable branch, confirm the Python CI check fails, then remove the change and confirm a passing run. Do not use a fake secret: Gitleaks scans Git history. | The relevant test job fails and reports the failing test. | Not run | — |
