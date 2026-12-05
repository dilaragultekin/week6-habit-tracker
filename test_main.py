from datetime import date, timedelta

from fastapi.testclient import TestClient

from main import app, current_streak, parse_days

client = TestClient(app)


def test_create_and_list_habit():
    r = client.post("/habits", json={"name": "Read 20 minutes"})
    assert r.status_code == 200
    hid = r.json()["id"]
    r2 = client.get("/habits")
    assert r2.status_code == 200
    assert any(h["id"] == hid for h in r2.json())


def test_checkin_flow():
    hid = client.post("/habits", json={"name": "Stretch"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 200
    r2 = client.get(f"/habits/{hid}/checkins")
    assert r2.json() == ["2026-09-22"]


def test_checkin_unknown_habit_404():
    r = client.post("/habits/99999/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 404


# --- Streak tests ---


def test_streak_zero_no_checkins():
    """A new habit with no check-ins has streak 0."""
    hid = client.post("/habits", json={"name": "Streak zero"}).json()["id"]
    r = client.get(f"/habits/{hid}/streak")
    assert r.status_code == 200
    assert r.json()["streak"] == 0


def test_streak_zero_old_checkin():
    """A check-in from two days ago (with a gap today) gives streak 0."""
    hid = client.post("/habits", json={"name": "Old streak"}).json()["id"]
    two_days_ago = (date.today() - timedelta(days=2)).isoformat()
    client.post(f"/habits/{hid}/checkin", json={"day": two_days_ago})
    r = client.get(f"/habits/{hid}/streak")
    assert r.status_code == 200
    assert r.json()["streak"] == 0


def test_streak_today_only():
    """Check-in today → streak is 1."""
    hid = client.post("/habits", json={"name": "Today streak"}).json()["id"]
    today = date.today().isoformat()
    client.post(f"/habits/{hid}/checkin", json={"day": today})
    r = client.get(f"/habits/{hid}/streak")
    assert r.status_code == 200
    assert r.json()["streak"] == 1


def test_streak_consecutive_days():
    """Check-ins for today and the previous two days → streak is 3."""
    hid = client.post("/habits", json={"name": "Three day streak"}).json()["id"]
    for days_back in range(3):
        day = (date.today() - timedelta(days=days_back)).isoformat()
        client.post(f"/habits/{hid}/checkin", json={"day": day})
    r = client.get(f"/habits/{hid}/streak")
    assert r.status_code == 200
    assert r.json()["streak"] == 3


def test_streak_unknown_habit_404():
    r = client.get("/habits/99999/streak")
    assert r.status_code == 404


def test_streak_duplicate_checkins_same_day_count_once():
    """Two check-ins on the same day must not inflate the streak."""
    hid = client.post("/habits", json={"name": "Dupes"}).json()["id"]
    today = date.today().isoformat()
    client.post(f"/habits/{hid}/checkin", json={"day": today})
    client.post(f"/habits/{hid}/checkin", json={"day": today})
    r = client.get(f"/habits/{hid}/streak")
    assert r.json()["streak"] == 1


def test_streak_gap_yesterday_stops_count():
    """Today + two days ago (yesterday missing) -> streak is 1, not 2."""
    hid = client.post("/habits", json={"name": "Gap"}).json()["id"]
    for days_back in (0, 2):
        day = (date.today() - timedelta(days=days_back)).isoformat()
        client.post(f"/habits/{hid}/checkin", json={"day": day})
    r = client.get(f"/habits/{hid}/streak")
    assert r.json()["streak"] == 1


def test_streak_response_shape():
    hid = client.post("/habits", json={"name": "Shape"}).json()["id"]
    r = client.get(f"/habits/{hid}/streak")
    assert r.json() == {"habit_id": hid, "streak": 0}


# --- current_streak unit tests (fixed "today", no midnight flakiness) ---

TODAY = date(2026, 3, 1)  # day after Feb 28 in a non-leap year: crosses a month boundary


def test_current_streak_crosses_month_boundary():
    days = {date(2026, 3, 1), date(2026, 2, 28), date(2026, 2, 27)}
    assert current_streak(days, TODAY) == 3


def test_current_streak_ignores_future_checkins():
    days = {date(2026, 3, 2), date(2026, 3, 1)}
    assert current_streak(days, TODAY) == 1


def test_current_streak_zero_when_today_missing():
    assert current_streak({date(2026, 2, 28)}, TODAY) == 0
    assert current_streak(set(), TODAY) == 0


def test_streak_ignores_malformed_stored_day():
    """A bad stored day (e.g. 2026-02-30) must not break the endpoint (CodeRabbit finding)."""
    hid = client.post("/habits", json={"name": "Bad row"}).json()["id"]
    today = date.today().isoformat()
    client.post(f"/habits/{hid}/checkin", json={"day": "2026-02-30"})
    client.post(f"/habits/{hid}/checkin", json={"day": today})
    r = client.get(f"/habits/{hid}/streak")
    assert r.status_code == 200
    assert r.json()["streak"] == 1


def test_parse_days_skips_invalid_values():
    assert parse_days(["2026-03-01", "not-a-date", "2026-02-30", None]) == {date(2026, 3, 1)}
