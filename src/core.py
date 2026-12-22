"""Core configuration and path validation for Lucea Discover."""

import hashlib
import hmac
import re
import secrets
import sqlite3
from pathlib import Path

from app_errors import AppError
from lucea_engine import pdf_policy as pdf
from lucea_engine import text_policy as text

ITERATIONS = 600_000
MIN_PASSWORD_LENGTH = 12


def password_hash(password):
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AppError("AUTH_PASSWORD_TOO_SHORT", {"min": MIN_PASSWORD_LENGTH})
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"{ITERATIONS}${salt.hex()}${digest.hex()}"


def password_matches(password, encoded):
    try:
        rounds, salt, digest = encoded.split("$")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(actual, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


def connect_db(path):
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def add_missing_columns(db, table, definitions):
    """Apply static schema additions under the caller's write lock."""
    columns = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
    for column, kind in definitions.items():
        if column not in columns:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
    return definitions.keys() - columns


def open_db(path):
    conn = connect_db(path)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY, name TEXT NOT NULL, path TEXT UNIQUE NOT NULL,
        extensions TEXT NOT NULL DEFAULT '');
    CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES sources(id),
        state TEXT NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','running','done','failed')),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, started_at TEXT, completed_at TEXT, error TEXT);
    CREATE UNIQUE INDEX IF NOT EXISTS jobs_one_active_per_source ON jobs(source_id)
        WHERE state IN ('queued', 'running');
    CREATE INDEX IF NOT EXISTS jobs_by_source ON jobs(source_id,id);
    CREATE TABLE IF NOT EXISTS retired_sources(id INTEGER PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS cleanup_requests(
        id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL, mode TEXT NOT NULL CHECK(mode='all'),
        state TEXT NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','running','done','failed')),
        error TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        completed_at TEXT);
    CREATE TABLE IF NOT EXISTS id_sequences(name TEXT PRIMARY KEY, last_id INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS pending_scans(
        source_id INTEGER PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,
        job_id INTEGER UNIQUE NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
        directories TEXT NOT NULL, prepared_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        approved INTEGER NOT NULL DEFAULT 0);
    """)
    from diagnostics import init as init_diagnostics

    # The server and worker can race to add the same column at startup.
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        pdf.init(conn)
        text.init(conn)
        init_diagnostics(conn)
        new_source_columns = add_missing_columns(
            conn,
            "sources",
            {"index_revision": "INTEGER NOT NULL DEFAULT 0", "published": "INTEGER NOT NULL DEFAULT 0"},
        )
        if "published" in new_source_columns:
            # A failed rescan leaves the last successful index searchable.
            conn.execute(
                "UPDATE sources SET published=1 WHERE EXISTS "
                "(SELECT 1 FROM jobs WHERE jobs.source_id=sources.id AND state='done')"
            )
        add_missing_columns(conn, "retired_sources", {"name": "TEXT", "path": "TEXT"})
        add_missing_columns(
            conn,
            "jobs",
            {
                "scan_mode": "TEXT",
                "files_seen": "INTEGER",
                "files_processed": "INTEGER",
                "progress_phase": "TEXT",
                "elapsed_seconds": "REAL",
            },
        )

        # Reusing a source ID could make an old download link open a different file.
        conn.execute("INSERT OR IGNORE INTO id_sequences(name,last_id) VALUES('source',0)")
        conn.execute("""UPDATE id_sequences SET last_id=MAX(last_id, COALESCE((
            SELECT MAX(id) FROM (
                SELECT id FROM sources UNION ALL SELECT id FROM retired_sources
                UNION ALL SELECT source_id AS id FROM cleanup_requests
            )),0)) WHERE name='source'""")
    return conn


def _save_overrides(db, source_id, pdf_policy, text_policy):
    """An omitted field preserves the override. Explicit null restores inheritance."""
    if pdf_policy is not ...:
        pdf.save_override(db, source_id, pdf_policy)
    if text_policy is not ...:
        text.save_override(db, source_id, text_policy)


def add_source(db, name, path, extensions, *, pdf_policy=..., text_policy=...):
    with db:
        db.execute("BEGIN IMMEDIATE")
        source_id = db.execute(
            "UPDATE id_sequences SET last_id=last_id+1 WHERE name='source' RETURNING last_id"
        ).fetchone()[0]
        inserted = db.execute(
            "INSERT INTO sources(id,name,path,extensions) VALUES (?,?,?,?) ON CONFLICT(path) DO NOTHING",
            (source_id, name, path, extensions),
        )
        if not inserted.rowcount:
            raise AppError("SOURCE_ALREADY_EXISTS")
        _save_overrides(db, source_id, pdf_policy, text_policy)
        return source_id


def remove_source(db, source_id, purge=False):
    with db:
        db.execute("BEGIN IMMEDIATE")
        source = db.execute("SELECT name,path,published FROM sources WHERE id=?", (source_id,)).fetchone()
        if not source:
            raise AppError("SOURCE_NOT_FOUND")

        # A scan awaiting approval is safe to discard despite its 'running' state.
        if db.execute(
            "SELECT 1 FROM jobs WHERE source_id=? AND state='running' "
            "AND (progress_phase IS NULL OR progress_phase!='awaiting_approval')",
            (source_id,),
        ).fetchone():
            raise AppError("SCAN_IN_PROGRESS")

        # The worker checks retired_sources before deleting any index, even an empty one.
        if purge or (
            source["published"]
            and db.execute("SELECT 1 FROM lucea_documents WHERE source_id=? LIMIT 1", (source_id,)).fetchone()
        ):
            db.execute(
                "INSERT INTO retired_sources(id,name,path) VALUES (?,?,?)",
                (source_id, source["name"], source["path"]),
            )
        if purge:
            db.execute("INSERT INTO cleanup_requests(source_id,mode) VALUES (?, 'all')", (source_id,))
        db.execute("DELETE FROM jobs WHERE source_id=?", (source_id,))
        db.execute("DELETE FROM sources WHERE id=?", (source_id,))


def request_retired_cleanup(db, source_id):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM retired_sources WHERE id=?", (source_id,)).fetchone():
            raise AppError("SOURCE_RETIRED_NOT_FOUND")
        if db.execute("SELECT 1 FROM sources WHERE id=?", (source_id,)).fetchone():
            raise AppError("SOURCE_ACTIVE")
        if db.execute(
            "SELECT 1 FROM cleanup_requests WHERE source_id=? AND state IN ('queued','running')", (source_id,)
        ).fetchone():
            raise AppError("CLEANUP_ALREADY_ACTIVE")
        db.execute("INSERT INTO cleanup_requests(source_id,mode) VALUES (?, 'all')", (source_id,))


def update_source(db, source_id, name, extensions, *, pdf_policy=..., text_policy=...):
    with db:
        db.execute("BEGIN IMMEDIATE")
        stored_source = db.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()
        if not stored_source:
            raise AppError("SOURCE_NOT_FOUND")
        if db.execute(
            "SELECT 1 FROM jobs WHERE source_id=? AND state IN ('running','queued')", (source_id,)
        ).fetchone():
            raise AppError("SCAN_ALREADY_ACTIVE")
        db.execute("UPDATE sources SET name=?,extensions=? WHERE id=?", (name, extensions, source_id))
        _save_overrides(db, source_id, pdf_policy, text_policy)

        if stored_source["extensions"] != extensions:
            enqueue_index(db, source_id)


def enqueue_index(db, source_id):
    """Replace any pending review in the same transaction as the new job.

    The worker reclaims the old cache between jobs, after this transaction commits.
    """
    if db.execute(
        "SELECT 1 FROM cleanup_requests WHERE source_id=? AND state IN ('queued','running')", (source_id,)
    ).fetchone():
        raise AppError("CLEANUP_IN_PROGRESS")
    pending_scan = db.execute("SELECT job_id FROM pending_scans WHERE source_id=?", (source_id,)).fetchone()
    if pending_scan:
        # jobs_one_active_per_source counts scans awaiting approval as active.
        db.execute(
            "UPDATE jobs SET state='failed',error='SCAN_SUPERSEDED',"
            "progress_phase='failed',completed_at=CURRENT_TIMESTAMP WHERE id=?",
            (pending_scan["job_id"],),
        )
        db.execute("DELETE FROM pending_scans WHERE source_id=?", (source_id,))
    try:
        cursor = db.execute("INSERT INTO jobs(source_id) VALUES (?)", (source_id,))
    except sqlite3.IntegrityError as error:
        if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise AppError("SCAN_ALREADY_ACTIVE") from error
        if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY:
            raise AppError("SOURCE_NOT_FOUND") from error
        raise
    return cursor.lastrowid


def claim_index(db):
    """Reserve the oldest queued scan under the SQLite write lock."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        job = db.execute("SELECT id,source_id FROM jobs WHERE state='queued' ORDER BY id LIMIT 1").fetchone()
        if job:
            db.execute(
                "UPDATE jobs SET state='running',started_at=CURRENT_TIMESTAMP,completed_at=NULL,"
                "files_seen=0,files_processed=0,progress_phase='scanning',elapsed_seconds=0 WHERE id=?",
                (job["id"],),
            )
        return job


def resolve_directory(root, relative):
    archive = Path(root).resolve(strict=True)
    folder = Path(relative)
    if folder.is_absolute() or ".." in folder.parts:
        raise AppError("PATH_INVALID")

    # open_regular refuses symlinks even when they point inside the archive.
    target = archive / folder
    if target.resolve(strict=True) != target or not target.is_dir():
        raise AppError("FOLDER_INVALID")
    return target


def normalize_extensions(value):
    parts = [part.strip().lower().lstrip(".") for part in value.split(",") if part.strip()]
    if any(not re.fullmatch(r"[a-z0-9][a-z0-9_+-]{0,19}", part) for part in parts):
        raise AppError("EXTENSIONS_INVALID")
    return ",".join(dict.fromkeys(parts))
