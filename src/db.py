"""SQLite persistence layer. Single-file local DB — no server, no auth,
matching the project's explicit non-goals (no multi-tenancy/auth)."""
import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from src import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS problem_statements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    timeline TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS criteria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_statement_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    weight REAL NOT NULL DEFAULT 1.0,
    approved INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (problem_statement_id) REFERENCES problem_statements(id)
);

CREATE TABLE IF NOT EXISTS proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    parse_warnings TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id INTEGER NOT NULL,
    section TEXT,
    text TEXT NOT NULL,
    embedding BLOB NOT NULL,
    FOREIGN KEY (proposal_id) REFERENCES proposals(id)
);

CREATE TABLE IF NOT EXISTS relevance_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id INTEGER NOT NULL,
    criterion_id INTEGER NOT NULL,
    score REAL NOT NULL,
    rationale TEXT NOT NULL,
    evidence_chunk_id INTEGER,
    evidence_passage TEXT,
    FOREIGN KEY (proposal_id) REFERENCES proposals(id),
    FOREIGN KEY (criterion_id) REFERENCES criteria(id)
);

CREATE TABLE IF NOT EXISTS feasibility_assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id INTEGER NOT NULL,
    band TEXT NOT NULL,
    rationale TEXT NOT NULL,
    flagged_components TEXT,
    FOREIGN KEY (proposal_id) REFERENCES proposals(id)
);

CREATE TABLE IF NOT EXISTS originality_flags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id INTEGER NOT NULL,
    compared_to_proposal_id INTEGER,
    compared_to_corpus_item TEXT,
    similarity REAL NOT NULL,
    FOREIGN KEY (proposal_id) REFERENCES proposals(id)
);

CREATE TABLE IF NOT EXISTS triage_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id INTEGER NOT NULL UNIQUE,
    overall_relevance REAL NOT NULL,
    feasibility_band TEXT NOT NULL,
    originality_flagged INTEGER NOT NULL DEFAULT 0,
    summary TEXT NOT NULL,
    disposition TEXT NOT NULL,
    injection_detected INTEGER NOT NULL DEFAULT 0,
    injection_note TEXT,
    created_at REAL NOT NULL,
    FOREIGN KEY (proposal_id) REFERENCES proposals(id)
);

CREATE TABLE IF NOT EXISTS override_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id INTEGER NOT NULL,
    previous_disposition TEXT NOT NULL,
    new_disposition TEXT NOT NULL,
    reviewer_note TEXT,
    timestamp REAL NOT NULL,
    FOREIGN KEY (proposal_id) REFERENCES proposals(id)
);
"""


def get_path() -> Path:
    p = Path(config.DB_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


@contextmanager
def connect():
    conn = sqlite3.connect(get_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with connect() as conn:
        conn.executescript(SCHEMA)


def reset_db():
    """Wipe and recreate all tables. Useful for demos and tests."""
    path = get_path()
    if path.exists():
        path.unlink()
    init_db()


# --- generic helpers -------------------------------------------------

def insert(table: str, **fields) -> int:
    cols = ", ".join(fields.keys())
    placeholders = ", ".join("?" for _ in fields)
    with connect() as conn:
        cur = conn.execute(
            f"INSERT INTO {table} ({cols}) VALUES ({placeholders})",
            tuple(fields.values()),
        )
        return cur.lastrowid


def fetch_all(query: str, params: tuple = ()):
    with connect() as conn:
        return [dict(r) for r in conn.execute(query, params).fetchall()]


def fetch_one(query: str, params: tuple = ()):
    with connect() as conn:
        row = conn.execute(query, params).fetchone()
        return dict(row) if row else None


def now() -> float:
    return time.time()


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


def loads(s: str):
    return json.loads(s) if s else None
