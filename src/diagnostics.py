"""Temporary, shared diagnostic logging for the local indexing worker."""

import logging
import sqlite3
import time

logger = logging.getLogger(__name__)
DURATION_SECONDS = 30 * 60


def init(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS diagnostics (id INTEGER PRIMARY KEY CHECK(id=1), expires_at REAL NOT NULL)"
    )


def status(db):
    row = db.execute("SELECT expires_at FROM diagnostics WHERE id=1").fetchone()
    expires = row[0] if row and row[0] > time.time() else None
    return {"active": expires is not None, "expires_at": expires}


def set_enabled(db, enabled):
    expires = time.time() + DURATION_SECONDS if enabled else 0
    db.execute(
        "INSERT INTO diagnostics(id,expires_at) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET expires_at=excluded.expires_at",
        (expires,),
    )
    db.commit()
    return status(db)


def log_failure(db, label, error):
    try:
        detailed = status(db)["active"]
    except sqlite3.Error:
        detailed = False
    # Tracebacks can contain file paths and are opt-in for a limited time.
    logger.error("%s (%s)", label, type(error).__name__, exc_info=error if detailed else None)
