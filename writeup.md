# Week 6 — AI Code Review & Testing: Write-up

- **Repository:** TODO-REPO-LINK
- **PR 1 (Streak):** TODO-PR1-LINK
- **PR 2 (Validation):** TODO-PR2-LINK
- **Implementation agent:** TODO (e.g. Antigravity / Claude)
- **AI reviewer:** CodeRabbit

---

## Part I — Guardrails

| Command | What it catches |
|---|---|
| `black --check .` | Formatting drift. Exits 1 if any file would be reformatted (`black .` fixes it). |
| `ruff check .` | Rules `E/W` (style), `F` (unused imports, undefined names), `I` (import order), `B` (bugbear: likely bugs). |
| `pytest` | Behaviour regressions. Any failing test → exit code 1 → CI job fails. |

Setup and one-command check:

```bash
pip install -r requirements-dev.txt   # black and ruff pinned so local == CI
.\check.ps1                           # Windows: black → ruff → pytest, stops at first failure
```

**CI:** `.github/workflows/ci.yml` runs the same three steps on every push and pull request.

**Test isolation:** `conftest.py` points `main.DB_PATH` at a temporary file for every test,
so tests never write into the real `habits.db` and cannot depend on each other's data.

**Evidence that each guardrail fails the build:**

```text
# 1) Deliberately broken test (expected 200 instead of 404)
$ pytest -q
FAILED test_main.py::test_checkin_unknown_habit_404 - assert 404 == 200
1 failed, 2 passed
pytest exit code: 1          → CI step "Run tests" fails

# 2) Stray import added at the bottom of main.py
$ ruff check .
E402 Module level import not at top of file  → exit code 1

# 3) Unformatted line added
$ black --check .
would reformat main.py       → exit code 1
```

**A real catch:** the agent's first validation commit used `raise ValueError(...)` inside an
`except` block. Ruff's bugbear rule `B904` flagged it, so CI was red on that commit
(TODO: link to the red CI run). The fix (`from None`) is in the follow-up commit.

---

## PR 1 — Streak (`feature/streak`)

`GET /habits/{id}/streak` → `{"habit_id": 1, "streak": 3}`

Commits: (1) the agent's one-shot implementation; (2) fixes from my manual review.

### My manual review (line by line)

| # | Where | Issue | Type | Action |
|---|---|---|---|---|
| 1 | `get_streak` loop | Logic mixed into the endpoint and tied to `date.today()`, so it can only be tested with the real clock (tests may flake when run around midnight). | Testability | Extracted pure `current_streak(checked_days, today)` and unit-tested it with a fixed date. |
| 2 | Tests | Duplicate check-ins on the same day are handled by `DISTINCT` but not tested. | Test gap | Added `test_streak_duplicate_checkins_same_day_count_once`. |
| 3 | Tests | No test where yesterday is missing but earlier days exist (the main "streak breaks" case). | Test gap | Added `test_streak_gap_yesterday_stops_count`. |
| 4 | Tests | No month-boundary or future-date cases. | Test gap | Added `test_current_streak_crosses_month_boundary` and `..._ignores_future_checkins`. |
| 5 | SQL | `ORDER BY day DESC` is useless because the result goes into a set. | Clean-up | Removed. |
| 6 | Tests | Tests wrote into the real `habits.db`, so data leaked between runs. | Test isolation | Added `conftest.py` (temporary database per test). |
| 7 | `date.today()` | Uses the server's local date; a user in another timezone may see an off-by-one streak around midnight. | Design / tradeoff | Documented in the docstring; the proper fix (client sends its date or timezone) changes the API, so I left it out. |
| 8 | Response | Returns `habit_id` + `streak` instead of a bare integer. | API shape | Kept: self-describing and easy to extend. |

### AI review (CodeRabbit)

TODO: paste a short summary of each CodeRabbit comment (2–6 lines each) and link to it.

1. TODO
2. TODO

### Human vs AI — Streak

| Finding | Me | CodeRabbit |
|---|---|---|
| Testability of `date.today()` / extracted function | ✅ | TODO ✅/❌ |
| Duplicate same-day test | ✅ | TODO |
| Gap / month-boundary tests | ✅ | TODO |
| Timezone off-by-one | ✅ | TODO |
| TODO: anything CodeRabbit found that I missed | ❌ | ✅ |

**Where the AI was better:** TODO (example with link).
**Where the AI was worse:** TODO (e.g. noise, wrong or generic suggestions, missed X).

---

## PR 2 — Validation (`feature/validation`)

`POST /habits` and `POST /habits/{id}/checkin` now return **422** with a clear message for
empty names and malformed days.

Commits: (1) the agent's one-shot implementation; (2) fixes from my manual review.

### My manual review (line by line)

| # | Where | Issue | Type | Action |
|---|---|---|---|---|
| 1 | `day_must_be_iso_date` | **Bug:** on Python 3.11+ (our CI version), `date.fromisoformat` also accepts `"20260922"` and `"2026-W39-1"`. They passed validation and were stored raw, which breaks `ORDER BY day` and streak lookups. | Correctness | Added a strict `YYYY-MM-DD` regex (`re.ASCII`) before parsing; test `test_checkin_compact_and_week_formats_rejected`. |
| 2 | Same | `raise` inside `except` without `from` (ruff B904, CI red). | Lint / correctness | `raise ... from None`. |
| 3 | Same | One message for two different errors (wrong format vs impossible date such as `2026-02-30`). | Clear messages | Two specific messages; test checks the text. |
| 4 | Tests | Only status codes were checked, but the task asks for a *clear message*. | Test gap | `test_validation_messages_are_clear`. |
| 5 | Tests | Missing / `null` fields not tested. | Test gap | `test_missing_or_null_fields_rejected`. |
| 6 | `name` validator | Strips whitespace, so `"  Read  "` is stored as `"Read"`. Intended, but silent. | Behaviour | Kept; covered by `test_habit_name_is_stripped`. |
| 7 | `name` | No maximum length. | Tradeoff | Not required by the task; noted as follow-up. |
| 8 | Status code | 422 (FastAPI's default for body validation) rather than 400. | API shape | Kept: the task allows either, and 422 matches the rest of FastAPI's errors. |

### AI review (CodeRabbit)

TODO: summary of each comment with links.

1. TODO
2. TODO

### Human vs AI — Validation

| Finding | Me | CodeRabbit |
|---|---|---|
| Python 3.11 `fromisoformat` accepts compact/week formats | ✅ | TODO |
| B904 `raise from` | ✅ (via ruff) | TODO |
| Separate message for impossible dates | ✅ | TODO |
| Max-length on name | noted | TODO |
| TODO: anything CodeRabbit found that I missed | ❌ | ✅ |

**Where the AI was better:** TODO.
**Where the AI was worse:** TODO.

---

## What I learned

TODO: write 3–5 sentences in your own words after reading the CodeRabbit reviews. Points to
cover: (1) black/ruff/pytest are cheap and deterministic, so they should run first and the
LLM reviewer should not spend effort on style; (2) the bugbear rule caught a real issue in
the agent's code before any human or AI read it; (3) what CodeRabbit found that you missed,
and what it missed (for example the Python 3.11 date bug, if it did); (4) how far you would
trust an AI review on its own — e.g. as a second reviewer that widens coverage, not as the
approver.
