# Habit Tracker (Week 6)

A tiny FastAPI + SQLite service for habits and daily check-ins. Two features are added
on branches (`feature/streak`, `feature/validation`), each with its own PR and an AI review.

## Setup
```bash
pip install -r requirements-dev.txt   # app deps + black + ruff (pinned)
pytest                                # all tests should pass
uvicorn main:app --reload             # http://localhost:8000  (docs at /docs)
```

## Guardrails
| Command | What it catches |
|---|---|
| `black --check .` | Formatting drift (fails if any file would be reformatted). `black .` fixes it. |
| `ruff check .` | Unused imports, undefined names, import order, likely bugs (bugbear). |
| `pytest` | Behaviour regressions. A failing test makes pytest exit non-zero, which fails CI. |

`.\check.ps1` runs all three locally (Windows). `.github/workflows/ci.yml` runs the same
steps on every push and pull request. Tests use a temporary database (`conftest.py`), so
they never touch `habits.db`.

## Endpoints
- `POST /habits` `{ "name": ... }`
- `GET /habits`
- `POST /habits/{id}/checkin` `{ "day": "2026-09-22" }`
- `GET /habits/{id}/checkins`
- `GET /habits/{id}/streak` - consecutive days with a check-in, ending today

## Files
- `main.py` - the app
- `test_main.py` - pytest suite
- `conftest.py` - per-test temporary database
- `pyproject.toml` - black + ruff config
- `docs/TASKS.md` - the feature list
- `writeup.md` - assignment write-up
