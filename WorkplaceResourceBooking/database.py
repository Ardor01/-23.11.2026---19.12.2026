"""SQLite persistence layer. Each operation uses a short-lived connection."""
from __future__ import annotations
import os
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime
from security import hash_password

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("WORKPLACE_DB", BASE_DIR / "workplace.db"))
BACKUP_DIR = BASE_DIR / "backups"

SCHEMA = r"""
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE CHECK(length(name) BETWEEN 3 AND 40)
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL CHECK(length(trim(full_name)) BETWEEN 2 AND 120),
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role_id INTEGER NOT NULL REFERENCES roles(id),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login TEXT
);
CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    resource_type TEXT NOT NULL CHECK(length(trim(resource_type)) BETWEEN 2 AND 60),
    location TEXT NOT NULL DEFAULT '',
    capacity INTEGER NOT NULL DEFAULT 1 CHECK(capacity BETWEEN 1 AND 1000),
    description TEXT NOT NULL DEFAULT '',
    manager_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE RESTRICT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 3 AND 160),
    purpose TEXT NOT NULL DEFAULT '',
    booking_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    participants INTEGER NOT NULL DEFAULT 1 CHECK(participants BETWEEN 1 AND 1000),
    status TEXT NOT NULL DEFAULT 'Подтверждено' CHECK(status IN ('Подтверждено','Отменено')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK(start_time < end_time)
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0 CHECK(is_read IN (0,1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    entity TEXT NOT NULL,
    entity_id INTEGER,
    details TEXT NOT NULL DEFAULT '',
    ip_address TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_bookings_date_resource ON bookings(booking_date, resource_id, status);
CREATE INDEX IF NOT EXISTS idx_bookings_user_date ON bookings(user_id, booking_date);
CREATE INDEX IF NOT EXISTS idx_resources_active_name ON resources(is_active, name);
CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON notifications(user_id, is_read, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at DESC);
CREATE TRIGGER IF NOT EXISTS booking_no_overlap_insert
BEFORE INSERT ON bookings
WHEN NEW.status = 'Подтверждено'
BEGIN
    SELECT CASE WHEN EXISTS (
        SELECT 1 FROM bookings b
        WHERE b.resource_id = NEW.resource_id
          AND b.booking_date = NEW.booking_date
          AND b.status = 'Подтверждено'
          AND NEW.start_time < b.end_time
          AND NEW.end_time > b.start_time
    ) THEN RAISE(ABORT, 'booking_conflict') END;
END;
CREATE TRIGGER IF NOT EXISTS booking_no_overlap_update
BEFORE UPDATE OF resource_id, booking_date, start_time, end_time, status ON bookings
WHEN NEW.status = 'Подтверждено'
BEGIN
    SELECT CASE WHEN EXISTS (
        SELECT 1 FROM bookings b
        WHERE b.id <> NEW.id
          AND b.resource_id = NEW.resource_id
          AND b.booking_date = NEW.booking_date
          AND b.status = 'Подтверждено'
          AND NEW.start_time < b.end_time
          AND NEW.end_time > b.start_time
    ) THEN RAISE(ABORT, 'booking_conflict') END;
END;
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn


@contextmanager
def connection():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> tuple[str, str] | None:
    with connection() as conn:
        conn.executescript(SCHEMA)
        conn.execute("INSERT OR IGNORE INTO roles(name) VALUES ('Администратор')")
        conn.execute("INSERT OR IGNORE INTO roles(name) VALUES ('Пользователь')")
        admin_role = conn.execute("SELECT id FROM roles WHERE name='Администратор'").fetchone()[0]
        admin_email = os.environ.get("WORKPLACE_ADMIN_EMAIL", "admin@workplace.local").strip().lower()
        exists = conn.execute("SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
        bootstrap_credentials = None
        if not exists:
            # Never keep a default administrator password in source code.
            # If no secure environment value was supplied, generate a one-time secret.
            admin_password = os.environ.get("WORKPLACE_ADMIN_PASSWORD") or secrets.token_urlsafe(18)
            if len(admin_password) < 12:
                raise ValueError("WORKPLACE_ADMIN_PASSWORD must contain at least 12 characters")
            conn.execute(
                "INSERT INTO users(full_name,email,password_hash,role_id) VALUES(?,?,?,?)",
                ("Администратор системы", admin_email, hash_password(admin_password), admin_role),
            )
            bootstrap_credentials = (admin_email, admin_password)
        initial_resources = [
            ("Переговорная «Байкал»", "Переговорная", "Офис, этаж 1", 10, "Демонстрационный ресурс для проверки календаря."),
            ("Переговорная «Ангара»", "Переговорная", "Офис, этаж 2", 8, "Демонстрационный ресурс для проверки календаря."),
            ("Проектор для презентаций", "Оборудование", "Административная зона", 1, "Демонстрационная единица оборудования."),
            ("Комплект видеоконференцсвязи", "Оборудование", "Переговорная «Байкал»", 1, "Демонстрационный комплект оборудования."),
            ("Общее рабочее место № 1", "Рабочее место", "Офис, этаж 1", 1, "Демонстрационное общее рабочее место."),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO resources(name,resource_type,location,capacity,description) VALUES(?,?,?,?,?)",
            initial_resources,
        )
    return bootstrap_credentials


def audit(user_id, action, entity, entity_id=None, details="", ip=""):
    with connection() as conn:
        conn.execute(
            "INSERT INTO audit_logs(user_id,action,entity,entity_id,details,ip_address) VALUES(?,?,?,?,?,?)",
            (user_id, action, entity, entity_id, details[:1000], ip[:64]),
        )


def notify(user_id: int, title: str, message: str):
    with connection() as conn:
        conn.execute("INSERT INTO notifications(user_id,title,message) VALUES(?,?,?)", (user_id, title, message))


def create_backup() -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = BACKUP_DIR / f"workplace_backup_{stamp}.sqlite3"
    with connection() as src:
        target = sqlite3.connect(destination)
        try:
            src.backup(target)
        finally:
            target.close()
    return destination
