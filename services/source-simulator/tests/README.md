# Source simulator

The source simulator tests cover event contract validation, lifecycle
construction, and deterministic transaction generation.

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

The generator tests cover scenario mapping, input validation, reproducibility,
transaction counts, lifecycle shapes, and JSON-compatible output that can be
validated against `TransactionEvent`.

## Generate a JSON file

From the repository root, run:

```powershell
Set-Location 'services\source-simulator'
$env:PYTHONPATH = '.\src'

@'
import json
from datetime import datetime, timezone
from finstream_source_simulator.generator import generate_events

events = generate_events(
    count=100,
    seed=42,
    scenario="mixed",
    start_time=datetime(2026, 11, 27, tzinfo=timezone.utc),
)

with open("generated_events.json", "w", encoding="utf-8") as output_file:
    json.dump(events, output_file, indent=2)
'@ | python -
```

`count` is the number of transactions. A fixed UTC `start_time` makes output
repeatable for the same seed. The generated `generated_events.json` file is
ignored by Git.
