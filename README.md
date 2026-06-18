# Public Ops Status

A small deployable FastAPI status page for checking public HTTP endpoints such as Chainlog Server, EdgePower Coordinator, Discord bot health routes, or any arbitrary HTTP service.

No telemetry, tracking, credentials, database, or background workers are included. Checks run on demand when `/api/status` or `/` refreshes.

## Features

- Config-driven monitors from YAML, JSON, or `PUBLIC_OPS_MONITORS_JSON`
- `GET /health` service self-check
- `GET /api/status` live checks with state, latency, timestamps, and recent in-memory history
- Web status page at `/`
- Dockerfile and pytest suite

## Configure

Create `monitors.yaml`:

```yaml
monitors:
  - name: Chainlog Server
    url: https://chainlog.example.com/health
    expected_status: 200
    timeout: 5
    method: GET
  - name: EdgePower Coordinator
    url: https://edgepower.example.com/health
    expected_status: 200
    timeout: 3
    method: HEAD
  - name: Discord Bot Health
    url: https://discord-bot.example.com/healthz
    expected_status: 204
    timeout: 5
```

JSON files use the same shape:

```json
{
  "monitors": [
    {
      "name": "Example API",
      "url": "https://example.com/health",
      "expected_status": 200,
      "timeout": 5,
      "method": "GET"
    }
  ]
}
```

Inline env config is also supported:

```powershell
$env:PUBLIC_OPS_MONITORS_JSON='[{"name":"Example","url":"https://example.com","expected_status":200,"timeout":5}]'
```

## Run Locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[test]"
Copy-Item monitors.example.yaml monitors.yaml
uvicorn app.main:app --reload
```

Open `http://localhost:8000`.

## Test

```powershell
pytest
```

## Docker

```powershell
docker build -t public-ops-status .
docker run --rm -p 8000:8000 public-ops-status
```

To mount your own config:

```powershell
docker run --rm -p 8000:8000 -v ${PWD}\monitors.yaml:/app/monitors.yaml:ro public-ops-status
```

## API

`GET /health`

```json
{"status":"ok","service":"public-ops-status"}
```

`GET /api/status`

```json
{
  "ok": true,
  "checked_at": "2026-06-18T12:00:00+00:00",
  "monitors": [
    {
      "name": "Example",
      "url": "https://example.com/",
      "method": "GET",
      "expected_status": 200,
      "status_code": 200,
      "ok": true,
      "state": "up",
      "latency_ms": 42.1,
      "checked_at": "2026-06-18T12:00:00+00:00",
      "error": null
    }
  ],
  "history": {
    "Example": []
  }
}
```
