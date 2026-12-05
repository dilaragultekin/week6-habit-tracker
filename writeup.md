# Week 6 — AI Code Review & Testing: Write-up

- **Repository:** https://github.com/dilaragultekin/week6-habit-tracker
- **PR 1 (Streak):** https://github.com/dilaragultekin/week6-habit-tracker/pull/1
- **PR 2 (Validation):** https://github.com/dilaragultekin/week6-habit-tracker/pull/2
- **AI reviewer:** CodeRabbit (default "Chill" profile, no custom config)

---

## Part I — Guardrails

| Command | What it catches |
|---|---|
| `black --check .` | Formatting drift. Exits 1 if any file would be reformatted (`black .` fixes it). |
| `ruff check .` | Rules `E/W` (style), `F` (unused imports, undefined names, redefinitions), `I` (import order), `B` (bugbear: likely bugs). |
| `pytest` | Behaviour regressions. Any failing test → exit code 1 → CI job fails. |

Setup and one-command check:

```bash
pip install -r requirements-dev.txt   # black and ruff pinned so local == CI
.\check.ps1                           # Windows: black → ruff → pytest, stops at first failure
```

**CI:** `.github/workflows/ci.yml` runs the same three steps on every push and pull request.

> **CI status:** the workflow is configured, but GitHub Actions has not run on this new repository:
> the Actions tab shows "GitHub Actions is not currently enabled on this repository" even though
> *Settings → Actions → Allow all actions* is saved (also tried disable → re-enable and a new push).
> Actions works on my other repositories, so this looks like a GitHub-side issue with the new repo.
> Until it runs, the same three checks were run locally on each branch head: all pass
> (`main` 3 tests, `feature/streak` 16, `feature/validation` 13).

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

**A real catch:** the agent's first validation commit
([e67af68](https://github.com/dilaragultekin/week6-habit-tracker/commit/e67af68f315a32c89a445540815881cde4e33eae))
used `raise ValueError(...)` inside an `except` block. Ruff's bugbear rule flags it
(`git checkout e67af68 && ruff check .` → `B904`). The fix (`from None`) is in the next commit.
CodeRabbit never saw this: it reviewed the PR's final diff, where the issue was already fixed.

---

## PR 1 — Streak (`feature/streak`)

`GET /habits/{id}/streak` → `{"habit_id": 1, "streak": 3}`

Commits: agent one-shot ([e954643](https://github.com/dilaragultekin/week6-habit-tracker/commit/e9546437ccf94b8032be3f599038982a6dc42b19)) →
my manual-review fixes ([4802745](https://github.com/dilaragultekin/week6-habit-tracker/commit/480274588881991a5cc03d9de051e12cefa1b64d)) →
fix for CodeRabbit's finding ([18b0c78](https://github.com/dilaragultekin/week6-habit-tracker/commit/18b0c78d8bfa67a70bd20f4ad03446e8b611743e),
[792c3d9](https://github.com/dilaragultekin/week6-habit-tracker/commit/792c3d9ccd6487f043ff3ad9732aefc9aeeb7a84)) and its tests
([ece727f](https://github.com/dilaragultekin/week6-habit-tracker/commit/ece727f956587e9902c4f59446922e35e69764ef)).
Note: 18b0c78 was made in the GitHub web editor and accidentally appended the new file to the
old one (duplicate functions); 792c3d9 restores the intended file. Ruff (`F811` redefinition)
would have flagged 18b0c78. That is another case for running the guardrails on every commit.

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

Overall verdict: **Merge Risk: Moderate**, 1 actionable comment.

1. **Major · Stability** — [inline comment on `main.py`](https://github.com/dilaragultekin/week6-habit-tracker/pull/1#discussion_r4813056715):
   on this branch `CheckinIn.day` still accepts any string, so a client can store
   `"2026-02-30"`; after that `date.fromisoformat` raises on **every** streak request for that
   habit (permanent 500), and the API has no way to delete the bad row. It asked to skip
   malformed stored values and test a valid streak next to a malformed row, and noted that
   validating future writes alone does not repair existing data.
   → **Accepted and fixed:** `parse_days()` skips unparseable values;
   `test_streak_ignores_malformed_stored_day` and `test_parse_days_skips_invalid_values` added.
   After the fix CodeRabbit re-reviewed the PR automatically: **Merge Risk: Minimal**,
   no new actionable comments.
2. **Security notes** (summary comment): no new data exposure; the new route checks that the
   habit exists but not who owns it, which matches the existing API (there is no auth at all).
   → No action; out of scope for this app.

### Human vs AI — Streak

| Finding | Me | CodeRabbit |
|---|---|---|
| Endpoint crashes (500) on a malformed stored day | ❌ missed | ✅ found (Major) |
| Testability of `date.today()` / extract pure function | ✅ | ❌ |
| Duplicate same-day test | ✅ | ❌ |
| Gap / month-boundary / future-date tests | ✅ | ❌ (it only summarised them) |
| Useless `ORDER BY` | ✅ | ❌ |
| Test DB isolation (`conftest.py`) | ✅ | ❌ |
| Timezone off-by-one | ✅ | ❌ |

**Where the AI was better:** it reasoned across the whole data flow, not just the diff:
"the writer accepts any string" + "the reader parses every row" + "there is no delete route"
→ a permanent failure for that habit. I reviewed the streak code assuming dates in the DB are
valid, because the validation work lived on the *other* branch. CodeRabbit judged this branch
on its own, which is how it would actually be merged.

**Where the AI was worse:** it said nothing about test quality or design (clock-dependent tests,
missing edge cases, timezone). Its summary describes the tests but does not judge whether they
are enough. Most of my findings are of that kind.

---

## PR 2 — Validation (`feature/validation`)

`POST /habits` and `POST /habits/{id}/checkin` now return **422** with a clear message for
empty names and malformed days.

Commits: agent one-shot ([e67af68](https://github.com/dilaragultekin/week6-habit-tracker/commit/e67af68f315a32c89a445540815881cde4e33eae)) →
my manual-review fixes ([1aa4b6d](https://github.com/dilaragultekin/week6-habit-tracker/commit/1aa4b6ddc56589bfa730ada79da681d088c4dd3a)).

### My manual review (line by line)

| # | Where | Issue | Type | Action |
|---|---|---|---|---|
| 1 | `day_must_be_iso_date` | **Bug:** on Python 3.11+ (our CI version), `date.fromisoformat` also accepts `"20260922"` and `"2026-W39-1"`. They passed validation and were stored raw, which breaks `ORDER BY day` and streak lookups. | Correctness | Added a strict `YYYY-MM-DD` regex (`re.ASCII`) before parsing; test `test_checkin_compact_and_week_formats_rejected`. |
| 2 | Same | `raise` inside `except` without `from` (ruff B904). | Lint / correctness | `raise ... from None`. |
| 3 | Same | One message for two different errors (wrong format vs impossible date such as `2026-02-30`). | Clear messages | Two specific messages; test checks the text. |
| 4 | Tests | Only status codes were checked, but the task asks for a *clear message*. | Test gap | `test_validation_messages_are_clear`. |
| 5 | Tests | Missing / `null` fields not tested. | Test gap | `test_missing_or_null_fields_rejected`. |
| 6 | `name` validator | Strips whitespace, so `"  Read  "` is stored as `"Read"`. Intended, but silent. | Behaviour | Kept; covered by `test_habit_name_is_stripped`. |
| 7 | `name` | No maximum length. | Tradeoff | Not required by the task; noted as follow-up. |
| 8 | Status code | 422 (FastAPI's default for body validation) rather than 400. | API shape | Kept: the task allows either, and 422 matches the rest of FastAPI's errors. |

### AI review (CodeRabbit)

[Review summary](https://github.com/dilaragultekin/week6-habit-tracker/pull/2#issuecomment-7444423509):
**"No actionable comments"**, Merge Risk: Minimal. Non-blocking observations in the summary:

1. FastAPI and Pydantic are not pinned in `requirements.txt`, while the code relies on the
   Pydantic v2 `field_validator` API.
2. Validation only protects future writes; rows stored before this change are not repaired,
   and `GET /checkins` still sorts the stored strings as-is.
3. Clients that used to send now-invalid values must change their requests.

### Human vs AI — Validation

| Finding | Me | CodeRabbit |
|---|---|---|
| Python 3.11 `fromisoformat` accepts compact/week formats | ✅ | ❌ (reviewed the fixed version, so nothing to flag) |
| B904 `raise ... from` | ✅ (via ruff) | ❌ (already fixed in the final diff) |
| Separate message for impossible dates | ✅ | ❌ |
| Max length on name | ✅ noted | ❌ |
| Pydantic v2 used but not pinned | ❌ missed | ✅ |
| Existing bad rows are not repaired | ❌ missed | ✅ (same theme as its PR 1 finding) |

**Where the AI was better:** dependency and operations view: unpinned Pydantic v2 and
"what happens to data that is already in the database". I only looked at new requests.

**Where the AI was worse:** it reviews the PR's final diff, not commit by commit, so it could not
tell me that the agent's first version had a real bug (Python 3.11 date formats) and a lint error.
The human review and ruff caught those. It also gave no feedback on whether the tests were
strong enough.

---

## What I learned

Deterministic guardrails should run first and on every commit: ruff caught the agent's
`raise`-without-`from` and would have caught my own broken web-editor commit, without anyone
reading the code. CodeRabbit was most useful where I was weakest: it followed the data across the
whole system and found a real 500 that I missed because I assumed the other branch's validation
was in place. My manual review was stronger on test quality, edge cases and design (testability,
timezone, the Python 3.11 date bug), which the AI barely commented on. I am comfortable using an AI
review as a second reviewer that widens coverage, but not as the approver: it said "no actionable
comments" on a PR whose first version had a real bug, because it only saw the fixed diff.
