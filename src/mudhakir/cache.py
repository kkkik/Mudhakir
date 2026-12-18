import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def fingerprint(*parts: object) -> str:
    return hashlib.sha256(
        json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


class Cache:
    def __init__(self, path: Path | None = None):
        self.path = path or Path.home() / ".cache/mudhakir/results.db"
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path.touch(mode=0o600, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS results (id TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )

    def get(self, key: str) -> str | None:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT value FROM results WHERE id=?", (key,)).fetchone()
            return str(row[0]) if row else None

    def put(self, key: str, value: str) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR REPLACE INTO results VALUES (?,?)", (key, value))
