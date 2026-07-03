"""Per-test isolated SQLite DB: each test gets its own fresh database via
tmp_path, so tests never share state and can run in any order."""
import os
import sys
from pathlib import Path

import pytest

# Ensure project root is on path (belt-and-suspenders alongside root conftest.py)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Force mock mode so no API key is ever needed in the test suite
os.environ["MOCK_MODE"] = "true"


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Give every test its own fresh SQLite database."""
    db_path = tmp_path / "test_triage.sqlite3"
    monkeypatch.setenv("DB_PATH", str(db_path))

    # Reload config so DB_PATH picks up the monkeypatched env var
    import importlib
    import src.config as cfg
    import src.db as db_module

    monkeypatch.setattr(cfg, "DB_PATH", str(db_path))
    monkeypatch.setattr(db_module, "get_path", lambda: db_path)

    db_module.init_db()
    yield db_path
