"""Test isolation: every test runs against a fresh, temporary SQLite file.

Without this, tests write into the real ``habits.db`` next to ``main.py`` and leave
data behind between runs, which can hide bugs and makes results order-dependent.
"""

import pytest

import main


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "test_habits.db")
    main.init_db()
    yield
