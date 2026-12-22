"""Local MuPDF worker policy, with optional per-source overrides."""

import json

from app_errors import AppError

DEFAULTS = {
    "timeout_seconds": 60,
    "recycle_mb": 512,
    "max_memory_mb": 0,
    "max_documents": 100,
    "max_file_mb": 64,
}
BOUNDS = {
    "timeout_seconds": (1, 3600),
    "recycle_mb": (0, 65536),
    "max_memory_mb": (0, 65536),
    "max_documents": (1, 10000),
    "max_file_mb": (1, 512),
}


def validate(value):
    if not isinstance(value, dict) or set(value) != set(DEFAULTS):
        raise AppError("EXTRACTOR_PDF_CONFIG_INVALID")
    for key, (low, high) in BOUNDS.items():
        if type(value[key]) is not int or not low <= value[key] <= high:
            raise AppError("EXTRACTOR_PDF_FIELD_INVALID", {"field": key})
    if value["max_memory_mb"] and value["recycle_mb"] and value["recycle_mb"] > value["max_memory_mb"]:
        raise AppError("EXTRACTOR_PDF_RECYCLE_LIMIT")
    return dict(value)


def init(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS local_agent_settings (id INTEGER PRIMARY KEY CHECK(id=1), pdf_policy TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS source_pdf_settings (source_id INTEGER PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE, pdf_policy TEXT NOT NULL)"
    )


def get_default(db):
    row = db.execute("SELECT pdf_policy FROM local_agent_settings WHERE id=1").fetchone()
    return stored_policy(row[0]) if row else dict(DEFAULTS)


def get_override(db, source_id):
    row = db.execute("SELECT pdf_policy FROM source_pdf_settings WHERE source_id=?", (source_id,)).fetchone()
    return stored_policy(row[0]) if row else None


def stored_policy(encoded):
    value = json.loads(encoded)
    if isinstance(value, dict) and "max_file_mb" not in value:
        value["max_file_mb"] = DEFAULTS["max_file_mb"]
    return validate(value)


def save_default(db, policy):
    db.execute(
        "INSERT INTO local_agent_settings(id,pdf_policy) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET pdf_policy=excluded.pdf_policy",
        (json.dumps(validate(policy)),),
    )


def save_override(db, source_id, policy):
    if not db.execute("SELECT 1 FROM sources WHERE id=?", (source_id,)).fetchone():
        raise AppError("SOURCE_NOT_FOUND")
    if db.execute(
        "SELECT 1 FROM jobs WHERE source_id=? AND state IN ('queued','running')", (source_id,)
    ).fetchone():
        raise AppError("SCAN_ALREADY_ACTIVE")
    if policy is None:
        db.execute("DELETE FROM source_pdf_settings WHERE source_id=?", (source_id,))
    else:
        db.execute(
            "INSERT INTO source_pdf_settings(source_id,pdf_policy) VALUES(?,?) ON CONFLICT(source_id) DO UPDATE SET pdf_policy=excluded.pdf_policy",
            (source_id, json.dumps(validate(policy))),
        )
