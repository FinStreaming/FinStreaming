# Source simulator tests

These tests verify that `TransactionEvent` accepts a valid event and rejects
invalid event data. The invalid-input tests are expected to pass: they pass
when Pydantic raises a `ValidationError` for each invalid payload.

## Requirements

- Python 3.11 or newer
- Pydantic 2

## Run the tests in PowerShell

From the repository root:

```powershell
Set-Location 'services\source-simulator'
$env:PYTHONPATH = '.\src'
python -m unittest discover -s tests -p 'test_*.py' -v
```

The command should report 8 tests passing. The test files can also be run
individually:

```powershell
python -m unittest discover -s tests -p 'test_events_valid.py' -v
python -m unittest discover -s tests -p 'test_events_invalid.py' -v
```

## Lifecycle tests

`test_lifecycle.py` checks the successful, declined, and refunded lifecycle
scenarios. It also checks that invalid lifecycle data is rejected, including
wrong scenario order, non-consecutive sequences, mismatched transaction IDs,
duplicate event IDs, non-UTC timestamps, and equal or backwards timestamps.

Run only the lifecycle tests with:

```powershell
python -m unittest discover -s tests -p 'test_lifecycle.py' -v
```

The original count of 8 tests above refers to the event validation tests. With
the 11 lifecycle tests added, the complete suite should report 19 passing tests.
