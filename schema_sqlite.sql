-- schema_sqlite.sql
-- Database schema for the bot (SQLite)
-- Generated on 2025-10-22

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_bot_token TEXT,
    tg_chat_id TEXT,
    xray_executable TEXT,
    xray_restart_command TEXT,
    lang TEXT,
    last_sync TEXT -- store as ISO8601 string
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL UNIQUE,
    username TEXT,
    full_name TEXT,
    is_admin INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (DATETIME('now')),
    last_active TEXT
);

CREATE TABLE IF NOT EXISTS xray_clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT NOT NULL UNIQUE,
    email TEXT,
    inbound_tag TEXT,
    created_at TEXT NOT NULL DEFAULT (DATETIME('now')),
    expires_at TEXT,
    traffic_limit_gb REAL,
    used_gb REAL NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    note TEXT
);

CREATE TABLE IF NOT EXISTS subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    client_id INTEGER NOT NULL,
    start_date TEXT NOT NULL DEFAULT (DATETIME('now')),
    end_date TEXT,
    status TEXT NOT NULL DEFAULT 'active', -- active | expired | paused
    traffic_limit_gb REAL,
    used_gb REAL NOT NULL DEFAULT 0,
    auto_renew INTEGER NOT NULL DEFAULT 0,
    note TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (client_id) REFERENCES xray_clients(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    action TEXT NOT NULL,
    timestamp TEXT NOT NULL DEFAULT (DATETIME('now')),
    details TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_users_tg_id               ON users (tg_id);
CREATE INDEX IF NOT EXISTS idx_xray_clients_expires_at   ON xray_clients (expires_at);
CREATE INDEX IF NOT EXISTS idx_xray_clients_is_active    ON xray_clients (is_active);
CREATE INDEX IF NOT EXISTS idx_subscriptions_end_date    ON subscriptions (end_date);
CREATE INDEX IF NOT EXISTS idx_subscriptions_status      ON subscriptions (status);
CREATE INDEX IF NOT EXISTS idx_logs_timestamp            ON logs (timestamp);

-- Seed: ensure there is at least one row in settings.
INSERT OR IGNORE INTO settings (id) VALUES (1);

-- Example updates for settings (uncomment and edit):
-- UPDATE settings SET tg_bot_token = '123:ABC', tg_chat_id = '11111111,22222222', lang = 'ru' WHERE id = 1;
