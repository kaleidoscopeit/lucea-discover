"""Single local worker loop, with exclusive ownership of the local state."""

import fcntl
import logging
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from core import claim_index, open_db
from diagnostics import log_failure

from . import local


def fail_interrupted(db, job_id=None, cleanup_id=None):
    """Mark only the acquired operation that is still running as failed."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        if job_id is not None:
            db.execute(
                """UPDATE jobs SET state='failed',error='SCAN_FAILED',
                progress_phase='failed',completed_at=CURRENT_TIMESTAMP
                WHERE id=? AND state='running'
                  AND NOT EXISTS (SELECT 1 FROM pending_scans WHERE job_id=jobs.id)""",
                (job_id,),
            )
        if cleanup_id is not None:
            db.execute(
                """UPDATE cleanup_requests SET state='failed',error='CLEANUP_FAILED',
                completed_at=CURRENT_TIMESTAMP WHERE id=? AND state='running'""",
                (cleanup_id,),
            )


def _publish_approved(db):
    approved = db.execute(
        "SELECT job_id FROM pending_scans WHERE approved=1 ORDER BY job_id LIMIT 1"
    ).fetchone()
    if not approved:
        return False
    job_id = approved["job_id"]
    try:
        local.publish(db, job_id)
    except Exception as error:  # noqa: BLE001 - a broken cache must not stall the queue
        log_failure(db, "Scan publication failed", error)
        with db:
            db.execute("BEGIN IMMEDIATE")
            # A concurrent rescan may already have superseded the failed cache.
            if db.execute("DELETE FROM pending_scans WHERE job_id=?", (job_id,)).rowcount:
                db.execute(
                    """UPDATE jobs SET state='failed',error='SCAN_FAILED',progress_phase='failed',
                              completed_at=CURRENT_TIMESTAMP WHERE id=?""",
                    (job_id,),
                )
    return True


def _claim_cleanup(db):
    with db:
        return db.execute("""UPDATE cleanup_requests SET state='running' WHERE id=(
            SELECT id FROM cleanup_requests WHERE state='queued' ORDER BY id LIMIT 1)
            RETURNING id,source_id,mode""").fetchone()


def _work(db, archive):
    """Retry recovery before claiming more work if SQLite was temporarily unavailable."""
    interrupted = None
    while True:
        job = None
        request = None
        try:
            if interrupted is not None:
                fail_interrupted(db, *interrupted)
                interrupted = None
            try:
                local.clean_orphan_caches(db)
            except OSError as error:
                log_failure(db, "Scan cache cleanup failed", error)
            if _publish_approved(db):
                continue
            job = claim_index(db)
            if job:
                local.scan(db, job, archive)
                continue
            request = _claim_cleanup(db)
            if request:
                local.cleanup(db, request)
                continue
        except Exception as error:  # noqa: BLE001 - recover the job and keep the worker alive
            db.rollback()
            log_failure(db, "Lucea worker failed", error)
            if job or request:
                interrupted = (job["id"] if job else None, request["id"] if request else None)
                try:
                    fail_interrupted(db, *interrupted)
                    interrupted = None
                except sqlite3.Error as recovery_error:
                    db.rollback()
                    log_failure(db, "Worker recovery failed", recovery_error)
        time.sleep(1)


def run(db_path, archive):
    lock_path = Path(str(db_path) + ".worker.lock")
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            logging.getLogger(__name__).error("Another Lucea worker is already running")
            return
        with closing(open_db(db_path)) as db:
            local.init(db)
            db.execute(
                "UPDATE jobs SET state='queued',started_at=NULL WHERE state='running' AND (progress_phase IS NULL OR progress_phase!='awaiting_approval')"
            )
            db.execute("UPDATE cleanup_requests SET state='queued' WHERE state='running'")
            db.commit()
            try:
                local.clean_legacy_caches(db)
            except OSError as error:
                log_failure(db, "Old scan cache cleanup failed", error)
            _work(db, archive)
