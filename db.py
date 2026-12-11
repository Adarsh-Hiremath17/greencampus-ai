import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")
DEFAULT_DB = Path(__file__).with_name("greencampus.db")


@contextmanager
def connect():
    """Open the database, create tables if needed, commit on success."""
    conn = sqlite3.connect(os.environ.get("GREENCAMPUS_DB", DEFAULT_DB))
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA.read_text())
        with conn:
            yield conn
    finally:
        conn.close()
