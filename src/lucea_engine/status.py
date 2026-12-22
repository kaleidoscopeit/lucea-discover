"""Read the source dashboard and recent activity from one published snapshot."""

import json

from . import pdf_policy, text_policy

# While waiting for approval, elapsed time ends at staging, even after a restart.
SCAN_FIELDS = """
    j.id,j.source_id,j.state,j.error,j.created_at,j.started_at,j.completed_at,
    j.files_seen,j.files_processed,j.progress_phase,j.scan_mode,
    CASE WHEN j.state='running' AND j.progress_phase IS NOT 'awaiting_approval'
         THEN MAX(0,unixepoch('now')-unixepoch(j.started_at))
         ELSE COALESCE(j.elapsed_seconds,MAX(0,unixepoch(j.completed_at)-unixepoch(j.started_at)))
    END AS duration_seconds"""


# Jobs store only a code. Field names and limits are unavailable when reading history.
_HISTORY_CODES = {
    "INVALID_PATH": "PATH_INVALID",
    "INVALID_FILE": "FILE_INVALID",
    "FOLDER_OUT_OF_ROOT_OR_INVALID": "FOLDER_INVALID",
    "INVALID_MUPDF_CONFIGURATION": "EXTRACTOR_PDF_CONFIG_INVALID",
    "INVALID_PDF_POLICY_FIELD": "EXTRACTOR_PDF_CONFIG_INVALID",
    "EXTRACTOR_PDF_FIELD_INVALID": "EXTRACTOR_PDF_CONFIG_INVALID",
    "THE_RECYCLING_THRESHOLD_CANNOT_EXCEED_THE_MEMORY_LIMIT": "EXTRACTOR_PDF_RECYCLE_LIMIT",
    "INVALID_TEXT_CONFIGURATION": "EXTRACTOR_TEXT_CONFIG_INVALID",
    "INVALID_DETECTION_OPTION": "EXTRACTOR_TEXT_DETECTION_INVALID",
    "TEXT_ENCODING_NOT_SUPPORTED": "EXTRACTOR_TEXT_ENCODING_UNSUPPORTED",
    "THE_MAXIMUM_SIZE_OF_TEXT_FILES_MUST_BE_BETWEEN_1_AND_128_MIB": "EXTRACTOR_TEXT_CONFIG_INVALID",
    "EXTRACTOR_TEXT_SIZE_INVALID": "EXTRACTOR_TEXT_CONFIG_INVALID",
}
_HISTORY_CODES.update(
    {code: code for code in (*_HISTORY_CODES.values(), "SCAN_SUPERSEDED", "SOURCE_NOT_FOUND")}
)


def _history(rows, fallback):
    """Translate legacy scan failures on read without exposing stored exception text."""
    for row in rows:
        item = dict(row)
        if item["error"]:
            item["error"] = _HISTORY_CODES.get(item["error"], fallback)
        yield item


def _summary(counts, latest, last_success):
    result = {
        key: counts.get(key, 0)
        for key in (
            "text_detected",
            "encoding_uncertain",
            "metadata",
            "unsupported_encoding",
            "too_large",
            "pdf_no_text",
            "pdf_encrypted",
            "pdf_invalid",
            "pdf_error",
            "pdf_timeout",
            "pdf_memory_limit",
        )
    }
    result["other"] = sum(
        n
        for kind, n in counts.items()
        if kind not in result and kind not in ("text", "pdf_page_limit", "pdf_text_limit")
    )
    result.update(
        total=sum(counts.values()),
        text=counts.get("text", 0) + result["text_detected"],
        pdf_limit=counts.get("pdf_page_limit", 0) + counts.get("pdf_text_limit", 0),
        latest=latest,
        last_success=last_success,
    )
    return result


def _sources(db):
    counts = {}
    for row in db.execute("""SELECT d.source_id,d.extraction,COUNT(*) AS n FROM lucea_documents d
            GROUP BY d.source_id,d.extraction"""):
        counts.setdefault(row["source_id"], {})[row["extraction"]] = row["n"]

    # History is capped independently. Every source still needs its own latest job.
    rows = db.execute(f"""SELECT {SCAN_FIELDS} FROM sources s JOIN jobs j
        ON j.id=(SELECT MAX(id) FROM jobs WHERE source_id=s.id)""")
    latest = {job["source_id"]: job for job in _history(rows, "SCAN_FAILED")}
    for row in db.execute("""SELECT s.id,s.name,s.path,s.extensions,s.published,s.index_revision,
            p.pdf_policy,t.text_policy,a.job_id,a.directories,a.prepared_at,a.approved,
            j.completed_at AS last_success
        FROM sources s
        LEFT JOIN source_pdf_settings p ON p.source_id=s.id
        LEFT JOIN source_text_settings t ON t.source_id=s.id
        LEFT JOIN pending_scans a ON a.source_id=s.id
        LEFT JOIN jobs j ON j.id=(SELECT MAX(id) FROM jobs WHERE source_id=s.id AND state='done')
        ORDER BY s.name"""):
        source = {
            key: row[key] for key in ("id", "name", "path", "extensions", "published", "index_revision")
        }
        source["pdf_policy_override"] = (
            pdf_policy.stored_policy(row["pdf_policy"]) if row["pdf_policy"] else None
        )
        source["text_policy_override"] = (
            text_policy.stored_policy(row["text_policy"]) if row["text_policy"] else None
        )
        source["pending_scan"] = (
            {
                "job_id": row["job_id"],
                "directories": json.loads(row["directories"]),
                "prepared_at": row["prepared_at"],
                "approved": bool(row["approved"]),
            }
            if row["job_id"]
            else None
        )
        job = latest.get(row["id"])
        source["summary"] = (
            _summary(counts.get(row["id"], {}), job, row["last_success"]) if job or row["published"] else None
        )
        yield source


def dashboard(db):
    db.execute("BEGIN")
    jobs = db.execute(f"""SELECT {SCAN_FIELDS},s.name FROM jobs j JOIN sources s ON s.id=j.source_id
                           ORDER BY j.id DESC LIMIT 20""")
    cleanups = db.execute(
        "SELECT id,source_id,state,error,created_at,completed_at FROM cleanup_requests ORDER BY id DESC LIMIT 20"
    )
    retired = db.execute("""SELECT r.id,r.name,r.path,c.state,c.error FROM retired_sources r
        LEFT JOIN cleanup_requests c ON c.id=(SELECT MAX(id) FROM cleanup_requests WHERE source_id=r.id AND mode='all')
        WHERE c.state IN ('queued','running','failed')
           OR EXISTS (SELECT 1 FROM lucea_documents WHERE source_id=r.id)
        ORDER BY r.id DESC""")
    return {
        "sources": list(_sources(db)),
        "jobs": list(_history(jobs, "SCAN_FAILED")),
        "cleanups": list(_history(cleanups, "CLEANUP_FAILED")),
        "retired": list(_history(retired, "CLEANUP_FAILED")),
    }
