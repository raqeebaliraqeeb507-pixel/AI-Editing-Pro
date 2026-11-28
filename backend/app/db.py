import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import date

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    device_id TEXT PRIMARY KEY,
    is_pro INTEGER NOT NULL DEFAULT 0,
    credits INTEGER NOT NULL DEFAULT 0,
    created REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS videos (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    created REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    status TEXT NOT NULL,
    video_id TEXT,
    error TEXT,
    charged INTEGER NOT NULL DEFAULT 0,
    created REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS usage (
    device_id TEXT NOT NULL,
    day TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (device_id, day)
);
"""


@contextmanager
def conn():
    c = sqlite3.connect(settings.db_path, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def init_db() -> None:
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    with conn() as c:
        c.executescript(SCHEMA)


# ---------- users & credits ----------
def get_user(device_id: str) -> dict:
    with conn() as c:
        c.execute(
            "INSERT OR IGNORE INTO users (device_id, is_pro, credits, created) VALUES (?, 0, ?, ?)",
            (device_id, settings.starter_credits, time.time()),
        )
        row = c.execute("SELECT * FROM users WHERE device_id = ?", (device_id,)).fetchone()
        return dict(row)


def try_deduct(device_id: str, amount: int) -> bool:
    """Atomic: succeeds only if the balance covers the amount."""
    with conn() as c:
        cur = c.execute(
            "UPDATE users SET credits = credits - ? WHERE device_id = ? AND credits >= ?",
            (amount, device_id, amount),
        )
        return cur.rowcount == 1


def add_credits(device_id: str, amount: int) -> None:
    get_user(device_id)
    with conn() as c:
        c.execute("UPDATE users SET credits = credits + ? WHERE device_id = ?", (amount, device_id))


def set_pro(device_id: str, is_pro: bool) -> None:
    get_user(device_id)
    with conn() as c:
        c.execute("UPDATE users SET is_pro = ? WHERE device_id = ?", (int(is_pro), device_id))


def usage_today(device_id: str) -> int:
    with conn() as c:
        row = c.execute(
            "SELECT count FROM usage WHERE device_id = ? AND day = ?", (device_id, date.today().isoformat())
        ).fetchone()
        return row["count"] if row else 0


def bump_usage(device_id: str) -> None:
    with conn() as c:
        c.execute(
            "INSERT INTO usage (device_id, day, count) VALUES (?, ?, 1) "
            "ON CONFLICT(device_id, day) DO UPDATE SET count = count + 1",
            (device_id, date.today().isoformat()),
        )


# ---------- videos ----------
def add_video(video_id: str, device_id: str) -> None:
    with conn() as c:
        c.execute("INSERT INTO videos (id, device_id, created) VALUES (?, ?, ?)", (video_id, device_id, time.time()))


def video_owner(video_id: str) -> str | None:
    with conn() as c:
        row = c.execute("SELECT device_id FROM videos WHERE id = ?", (video_id,)).fetchone()
        return row["device_id"] if row else None


def expired_videos(cutoff: float) -> list[str]:
    with conn() as c:
        return [r["id"] for r in c.execute("SELECT id FROM videos WHERE created < ?", (cutoff,))]


def delete_video_rows(ids: list[str]) -> None:
    with conn() as c:
        c.executemany("DELETE FROM videos WHERE id = ?", [(i,) for i in ids])


# ---------- jobs ----------
def create_job(device_id: str, charged: int) -> str:
    job_id = uuid.uuid4().hex
    with conn() as c:
        c.execute(
            "INSERT INTO jobs (id, device_id, status, charged, created) VALUES (?, ?, 'pending', ?, ?)",
            (job_id, device_id, charged, time.time()),
        )
    return job_id


def update_job(job_id: str, **fields) -> None:
    keys = ", ".join(f"{k} = ?" for k in fields)
    with conn() as c:
        c.execute(f"UPDATE jobs SET {keys} WHERE id = ?", (*fields.values(), job_id))


def get_job(job_id: str) -> dict | None:
    with conn() as c:
        row = c.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None


def fail_orphan_jobs() -> None:
    """After a restart, jobs that were running are gone. Fail them and refund the credits."""
    with conn() as c:
        rows = c.execute("SELECT id, device_id, charged FROM jobs WHERE status IN ('pending','running')").fetchall()
        for r in rows:
            c.execute(
                "UPDATE jobs SET status = 'failed', error = 'Server restarted, credits refunded' WHERE id = ?",
                (r["id"],),
            )
            if r["charged"]:
                c.execute("UPDATE users SET credits = credits + ? WHERE device_id = ?", (r["charged"], r["device_id"]))
