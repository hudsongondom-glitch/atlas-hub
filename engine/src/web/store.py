"""The website's memory: accounts, which business belongs to whom, connector status and activity counts.

Everything is kept in one SQLite file (a database that is a single file, built into Python) in engine/db/.
Secrets such as WhatsApp tokens are never stored here: they stay in engine/.env.
Activity is counted only: no phone numbers and no message text are ever stored.
"""
import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from packs import ROOT

DB_FILE = Path(os.getenv("ATLAS_SITE_DB") or ROOT / "db" / "site.sqlite3")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DEFAULT_TIMEZONE = "Africa/Harare"
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS businesses (
    slug TEXT PRIMARY KEY,               -- the folder name in clients/
    owner_id INTEGER NOT NULL REFERENCES users(id),
    hours TEXT NOT NULL DEFAULT '{}',    -- opening times per day, used to count after-hours messages
    timezone TEXT NOT NULL DEFAULT 'Africa/Harare',
    tested INTEGER NOT NULL DEFAULT 0,   -- 1 once the owner has tried the bot
    docs_done INTEGER NOT NULL DEFAULT 0,-- 1 once documents were added or the step was skipped
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS connectors (
    slug TEXT NOT NULL,
    kind TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'off',  -- off, testing or live
    settings TEXT NOT NULL DEFAULT '{}', -- only settings that are not secret
    updated TEXT NOT NULL,
    PRIMARY KEY (slug, kind)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL,
    at TEXT NOT NULL,                    -- UTC time
    channel TEXT NOT NULL,               -- test, whatsapp, whatsapp-demo, webchat
    after_hours INTEGER NOT NULL,
    handover INTEGER NOT NULL
);
"""


def now():
    return datetime.now(timezone.utc)


@contextmanager
def connect():
    """Open the database, create the tables the first time, and save the changes at the end."""
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        db = sqlite3.connect(DB_FILE)
        db.row_factory = sqlite3.Row   # Rows can be read by column name, like a dictionary
        try:
            db.executescript(SCHEMA)
            yield db
            db.commit()
        finally:
            db.close()


# Accounts

def create_user(name, email, password_hash):
    """Add an account and return its id. The very first account becomes the admin (you)."""
    with connect() as db:
        first = db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        cursor = db.execute("INSERT INTO users (name, email, password_hash, is_admin, created) VALUES (?, ?, ?, ?, ?)",
                            (name, email.lower(), password_hash, int(first), now().isoformat()))
        return cursor.lastrowid


def user_by_email(email):
    with connect() as db:
        return db.execute("SELECT * FROM users WHERE email = ?", (email.lower(),)).fetchone()


def user_by_id(user_id):
    with connect() as db:
        return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def all_users():
    with connect() as db:
        return db.execute("SELECT * FROM users ORDER BY id").fetchall()


# Businesses

def add_business(slug, owner_id, hours=None, tz=DEFAULT_TIMEZONE):
    with connect() as db:
        db.execute("INSERT INTO businesses (slug, owner_id, hours, timezone, created) VALUES (?, ?, ?, ?, ?)",
                   (slug, owner_id, json.dumps(hours or {}), tz, now().isoformat()))


def business(slug):
    with connect() as db:
        return db.execute("SELECT * FROM businesses WHERE slug = ?", (slug,)).fetchone()


def businesses_of(user_id):
    with connect() as db:
        return db.execute("SELECT * FROM businesses WHERE owner_id = ? ORDER BY created", (user_id,)).fetchall()


def all_businesses():
    with connect() as db:
        return db.execute("SELECT b.*, u.name AS owner_name, u.email AS owner_email FROM businesses b JOIN users u ON u.id = b.owner_id ORDER BY b.created").fetchall()


def mark_done(slug, step):
    """Tick off an onboarding step: 'tested' or 'docs_done'."""
    if step not in ("tested", "docs_done"):
        raise ValueError(step)
    with connect() as db:
        db.execute(f"UPDATE businesses SET {step} = 1 WHERE slug = ?", (slug,))


def set_hours(slug, hours):
    with connect() as db:
        db.execute("UPDATE businesses SET hours = ? WHERE slug = ?", (json.dumps(hours), slug))


# Connectors

def connector(slug, kind):
    """Status and settings of one connector, as a dictionary. A connector never set up is 'off'."""
    with connect() as db:
        row = db.execute("SELECT * FROM connectors WHERE slug = ? AND kind = ?", (slug, kind)).fetchone()
    if not row:
        return {"status": "off", "settings": {}, "updated": None}
    return {"status": row["status"], "settings": json.loads(row["settings"]), "updated": row["updated"]}


def save_connector(slug, kind, status=None, settings=None):
    current = connector(slug, kind)
    status = status or current["status"]
    settings = {**current["settings"], **(settings or {})}
    with connect() as db:
        db.execute("INSERT INTO connectors (slug, kind, status, settings, updated) VALUES (?, ?, ?, ?, ?) "
                   "ON CONFLICT(slug, kind) DO UPDATE SET status = excluded.status, settings = excluded.settings, updated = excluded.updated",
                   (slug, kind, status, json.dumps(settings), now().isoformat()))


def connectors_with_status(kind, status):
    """Businesses where this connector has this status, for example every business live on real WhatsApp."""
    with connect() as db:
        return [row["slug"] for row in db.execute("SELECT slug FROM connectors WHERE kind = ? AND status = ?", (kind, status))]


# Opening hours and activity

def is_open(hours, moment):
    """True if the business is open at this local time. hours = {"Monday": ["08:00", "17:00"], ...}; a missing day is closed.
    With no hours at all, the business counts as always open, so nothing is wrongly called after hours."""
    if not hours:
        return True
    times = hours.get(DAYS[moment.weekday()])
    if not times:
        return False
    opens, closes = times
    return opens <= moment.strftime("%H:%M") < closes


def record(slug, channel, handover, when=None):
    """Count one answered message. Never stores who wrote it or what they wrote."""
    row = business(slug)
    hours = json.loads(row["hours"]) if row else {}
    tz = ZoneInfo(row["timezone"] if row else DEFAULT_TIMEZONE)
    when = when or now()
    after_hours = not is_open(hours, when.astimezone(tz))
    with connect() as db:
        db.execute("INSERT INTO events (slug, at, channel, after_hours, handover) VALUES (?, ?, ?, ?, ?)",
                   (slug, when.isoformat(), channel, int(after_hours), int(bool(handover))))


def activity(slug, days=30, minutes_per_answer=2):
    """The pilot numbers for one business: real customer messages only, not the owner's own tests."""
    since = (now() - timedelta(days=days)).isoformat()
    with connect() as db:
        rows = db.execute("SELECT channel, after_hours, handover, at FROM events WHERE slug = ? AND at >= ? AND channel != 'test'", (slug, since)).fetchall()
        tests = db.execute("SELECT COUNT(*) FROM events WHERE slug = ? AND channel = 'test'", (slug,)).fetchone()[0]
    total = len(rows)
    handovers = sum(r["handover"] for r in rows)
    answered = total - handovers
    per_channel = {}
    for r in rows:
        per_channel[r["channel"]] = per_channel.get(r["channel"], 0) + 1
    per_day = {}
    for r in rows:
        day = r["at"][:10]
        per_day[day] = per_day.get(day, 0) + 1
    last_days = [(now() - timedelta(days=n)).date().isoformat() for n in range(13, -1, -1)]
    return {
        "total": total,
        "answered": answered,
        "after_hours": sum(r["after_hours"] for r in rows),
        "handovers": handovers,
        "per_channel": per_channel,
        "per_day": [(day, per_day.get(day, 0)) for day in last_days],
        "minutes_saved": answered * minutes_per_answer,
        "tests": tests,
        "days": days,
    }
