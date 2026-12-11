# HealthTrack

Patients log symptoms (description + severity 1-10), see them in a table, and view a 30-day average-severity line chart.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python seed.py patient-1     # optional: 30 days of demo data
python app.py                # http://localhost:5000
pytest                       # run tests
```

## API
| Method | Path | Notes |
|---|---|---|
| POST | `/api/patients/<id>/symptoms` | JSON `{description, severity}`. `201` on success, `400` with `{error, field}` on invalid input |
| GET | `/api/patients/<id>/symptoms` | All logs, ascending by timestamp |
| GET | `/api/patients/<id>/trend` | Daily average severity, last 30 days |

## Key decisions
- **Flask + SQLite (stdlib):** zero native dependencies, one-command setup, fits the data size.
- **Server-assigned timestamps** (UTC, microsecond precision) so clients can't forge or collide them; a `UNIQUE(patient_id, timestamp)` constraint plus a retry guarantees uniqueness.
- **Validation in two layers:** the API (`validate_entry`) is the source of truth; SQLite `CHECK` constraints are a backstop. Booleans, floats, and numeric strings are rejected for severity; descriptions are trimmed and capped at 500 chars.
- **SQL is parameterised everywhere**; patient IDs are restricted to `[A-Za-z0-9_-]{1,64}`; the UI writes user text with `textContent` (no XSS).
- **Front-end:** vanilla JS, no build step, inline SVG chart (no CDN). Failed submissions keep the user's input and show a network/server message.
- **Trend:** days with no logs are skipped rather than plotted as zero.

## Not done / with more time
Real authentication (patient ID is currently trusted from the URL), a provider-facing view, pagination, editing/deleting entries, and migrations.

## AI usage
- **Tool:** Claude (Anthropic).
- **Touched:** initial draft of the API, schema, front-end, tests and this README.
- **I verified/changed:** _(fill in honestly: e.g. ran the test suite, tried invalid inputs by hand, simulated a network failure by stopping the server, changed X…)_
