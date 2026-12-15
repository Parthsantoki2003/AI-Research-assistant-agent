"""SQLite initialization, migrations, checkpoint pruning, and persistent rate limiting."""
from __future__ import annotations

import os
import sqlite3
import time
from collections import defaultdict

from fastapi import HTTPException, status

from app.config import get_checkpoint_db_path, get_db_path, get_upload_dir

_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)


def init_app_db():
    try:
        os.makedirs(get_upload_dir(), exist_ok=True)
        conn = sqlite3.connect(get_db_path())
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS user_threads (
                thread_id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                title TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id),
                filename TEXT NOT NULL,
                original_name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                uploaded_at TEXT NOT NULL,
                UNIQUE(user_id, filename)
            );
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY,
                user_id INTEGER REFERENCES users(id),
                name TEXT NOT NULL,
                status TEXT NOT NULL,
                owner TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY,
                user_id INTEGER REFERENCES users(id),
                project_id INTEGER NOT NULL REFERENCES projects(id),
                metric_name TEXT NOT NULL,
                metric_value REAL NOT NULL,
                recorded_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS rate_limits (
                key TEXT NOT NULL,
                ts REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_rate_limits_key_ts ON rate_limits(key, ts);
            CREATE TABLE IF NOT EXISTS revoked_tokens (
                jti TEXT PRIMARY KEY,
                exp INTEGER NOT NULL
            );
        """)
        for tbl in ("projects", "metrics"):
            tbl_cols = [r[1] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
            if tbl_cols and "user_id" not in tbl_cols:
                conn.execute(f"ALTER TABLE {tbl} ADD COLUMN user_id INTEGER REFERENCES users(id)")

        cols = [r[1] for r in conn.execute("PRAGMA table_info(documents)").fetchall()]
        if "user_id" not in cols:
            conn.execute("BEGIN")
            try:
                conn.executescript("""
                    ALTER TABLE documents RENAME TO documents_legacy;
                    CREATE TABLE documents (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER REFERENCES users(id),
                        filename TEXT NOT NULL,
                        original_name TEXT NOT NULL,
                        file_path TEXT NOT NULL,
                        size_bytes INTEGER NOT NULL,
                        uploaded_at TEXT NOT NULL,
                        UNIQUE(user_id, filename)
                    );
                    INSERT INTO documents (id, user_id, filename, original_name, file_path, size_bytes, uploaded_at)
                    SELECT id, NULL, filename, original_name, file_path, size_bytes, uploaded_at FROM documents_legacy;
                    DROP TABLE documents_legacy;
                """)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        conn.commit()
        conn.close()
    except Exception as exc:
        print(f"[warn] Failed to initialize app database ({exc})")


def configure_and_prune_checkpoints():
    """Enable WAL mode on checkpoints.sqlite and remove orphaned checkpoint rows."""
    try:
        cp_conn = sqlite3.connect(get_checkpoint_db_path())
        try:
            cp_conn.execute("PRAGMA journal_mode=WAL;")
            cp_conn.execute("PRAGMA synchronous=NORMAL;")
            app_conn = sqlite3.connect(get_db_path())
            try:
                known_threads = {
                    r[0] for r in app_conn.execute("SELECT thread_id FROM user_threads").fetchall()
                }
            finally:
                app_conn.close()
            for tbl in ("checkpoints", "writes"):
                try:
                    existing_threads = {
                        r[0] for r in cp_conn.execute(f"SELECT DISTINCT thread_id FROM {tbl}").fetchall()
                    }
                    orphans = existing_threads - known_threads
                    if orphans:
                        cp_conn.executemany(
                            f"DELETE FROM {tbl} WHERE thread_id = ?",
                            [(t,) for t in orphans],
                        )
                except sqlite3.Error:
                    pass
            cp_conn.commit()
        finally:
            cp_conn.close()
    except Exception as exc:
        print(f"[warn] Could not configure/prune checkpoints DB ({exc})")


def check_rate_limit(key: str, max_calls: int, window_sec: int):
    now = time.time()
    cutoff = now - window_sec
    try:
        conn = sqlite3.connect(get_db_path())
        try:
            conn.execute("DELETE FROM rate_limits WHERE key = ? AND ts <= ?", (key, cutoff))
            count = conn.execute(
                "SELECT COUNT(*) FROM rate_limits WHERE key = ? AND ts > ?", (key, cutoff)
            ).fetchone()[0]
            if count >= max_calls:
                conn.commit()
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait a moment and try again.",
                )
            conn.execute("INSERT INTO rate_limits (key, ts) VALUES (?, ?)", (key, now))
            conn.commit()
            return
        finally:
            conn.close()
    except HTTPException:
        raise
    except sqlite3.Error:
        pass

    mono_now = time.monotonic()
    mono_cutoff = mono_now - window_sec
    bucket = [t for t in _RATE_BUCKETS[key] if t > mono_cutoff]
    if len(bucket) >= max_calls:
        _RATE_BUCKETS[key] = bucket
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a moment and try again.",
        )
    bucket.append(mono_now)
    _RATE_BUCKETS[key] = bucket
