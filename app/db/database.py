"""SQLite bootstrap for InstaKill. Uses the stdlib sqlite3 module (see R11)."""
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(
    os.getenv(
        "INSTAKILL_DB_PATH",
        str(Path(__file__).resolve().parent.parent.parent / "instakill.db"),
    )
).expanduser().resolve()


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS user (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS post (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES user(id),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    spam_status TEXT NOT NULL DEFAULT 'unchecked'
        CHECK (spam_status IN ('ok', 'spam', 'unchecked'))
);

CREATE TABLE IF NOT EXISTS follow (
    follower_id INTEGER NOT NULL REFERENCES user(id),
    followed_id INTEGER NOT NULL REFERENCES user(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (follower_id, followed_id),
    CHECK (follower_id <> followed_id)
);

CREATE TABLE IF NOT EXISTS like (
    user_id INTEGER NOT NULL REFERENCES user(id),
    post_id INTEGER NOT NULL REFERENCES post(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, post_id)
);
"""


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, factory=ClosingConnection)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(follow)").fetchall()
        }
        if "created_at" not in columns:
            conn.execute(
                "ALTER TABLE follow ADD COLUMN created_at TEXT"
            )
            conn.execute(
                "UPDATE follow SET created_at = datetime('now') "
                "WHERE created_at IS NULL"
            )
        post_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(post)").fetchall()
        }
        if "spam_status" not in post_columns:
            conn.execute(
                "ALTER TABLE post ADD COLUMN spam_status TEXT NOT NULL "
                "DEFAULT 'unchecked' "
                "CHECK (spam_status IN ('ok', 'spam', 'unchecked'))"
            )
        conn.commit()


if __name__ == "__main__":
    init_db()
    print(f"Initialized database at {DB_PATH}")
