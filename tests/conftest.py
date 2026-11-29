import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)

import pytest


@pytest.fixture
def tmpdb(tmp_path, monkeypatch):
    """Every test gets its own throw-away SQLite file; user data is never touched."""
    import database
    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "test_history.db"))
    database.init_db()
    return database
