# Source Simulator

The Source Simulator generates JSON transaction-event lifecycles. It requires
Python 3.12 and the packages listed in `requirements.txt`.

## Run locally

From the repository root in PowerShell:

```powershell
$env:PYTHONPATH = 'services\source-simulator\src'
python -m finstream_source_simulator --count 1 --seed 42 --scenario declined
```

`--scenario` accepts `success`, `declined`, `refunded`, or `mixed`. Generated
events are written as a JSON array to standard output.

## Build and run the container

From the repository root:

```powershell
docker build `
  --file services\source-simulator\Dockerfile `
  --tag finstream/source-simulator:local `
  services\source-simulator

docker run --rm finstream/source-simulator:local `
  --count 1 --seed 42 --scenario declined
```

CI builds the image without publishing it, then scans the image with Trivy for
fixable high and critical OS or Python-library vulnerabilities.
