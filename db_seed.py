"""One-time setup: python db_seed.py"""
import os
import sqlite3

DATABASE_PATH = os.environ.get("DATABASE_PATH", "./app.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), name TEXT NOT NULL, status TEXT NOT NULL,
    owner TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS metrics (
    id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), project_id INTEGER NOT NULL REFERENCES projects(id),
    metric_name TEXT NOT NULL, metric_value REAL NOT NULL, recorded_at TEXT NOT NULL
);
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
"""

PROJECTS = [
    (1, 1, "DocuChat Pro", "active", "parth", "2026-07-01"),
    (2, 1, "AssetTrack", "maintenance", "parth", "2026-05-20"),
    (3, 1, "IT Support Bot", "active", "parth", "2026-06-15"),
]
METRICS = [
    (1, 1, 1, "avg_response_latency_ms", 842.5, "2026-07-08"),
    (2, 1, 1, "ragas_faithfulness", 0.91, "2026-07-08"),
    (3, 1, 2, "uptime_pct", 99.4, "2026-07-01"),
    (4, 1, 3, "user_satisfaction", 4.3, "2026-07-05"),
]

conn = sqlite3.connect(DATABASE_PATH)
conn.executescript(SCHEMA)
conn.executemany("INSERT OR IGNORE INTO projects VALUES (?, ?, ?, ?, ?, ?)", PROJECTS)
conn.executemany("INSERT OR IGNORE INTO metrics VALUES (?, ?, ?, ?, ?, ?)", METRICS)
conn.commit()
conn.close()
print(f"Seeded {DATABASE_PATH}")
