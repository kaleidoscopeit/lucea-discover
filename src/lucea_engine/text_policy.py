"""Configuration of the local plain-text extractor."""

import json

from app_errors import AppError

DEFAULTS = {"max_file_mb": 8, "encoding": "utf-8-sig", "auto_detect": True}
ENCODINGS = {"utf-8-sig", "utf-16", "cp1252", "iso-8859-1"}
MIN_FILE_MB, MAX_FILE_MB = 1, 128


def validate(value):
    if not isinstance(value, dict) or set(value) != set(DEFAULTS):
        raise AppError("EXTRACTOR_TEXT_CONFIG_INVALID")
    if type(value["max_file_mb"]) is not int or not MIN_FILE_MB <= value["max_file_mb"] <= MAX_FILE_MB:
        raise AppError("EXTRACTOR_TEXT_SIZE_INVALID", {"min": MIN_FILE_MB, "max": MAX_FILE_MB})
    if not isinstance(value["encoding"], str) or value["encoding"] not in ENCODINGS:
        raise AppError("EXTRACTOR_TEXT_ENCODING_UNSUPPORTED")
    if type(value["auto_detect"]) is not bool:
        raise AppError("EXTRACTOR_TEXT_DETECTION_INVALID")
    return dict(value)


def init(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS local_text_settings (id INTEGER PRIMARY KEY CHECK(id=1), text_policy TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS source_text_settings (source_id INTEGER PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE, text_policy TEXT NOT NULL)"
    )


def get_default(db):
    row = db.execute("SELECT text_policy FROM local_text_settings WHERE id=1").fetchone()
    return stored_policy(row[0]) if row else dict(DEFAULTS)


def get_override(db, source_id):
    row = db.execute(
        "SELECT text_policy FROM source_text_settings WHERE source_id=?", (source_id,)
    ).fetchone()
    return stored_policy(row[0]) if row else None


def stored_policy(encoded):
    value = json.loads(encoded)
    if isinstance(value, dict) and "auto_detect" not in value:
        value["auto_detect"] = True
    return validate(value)


def save_default(db, policy):
    db.execute(
        "INSERT INTO local_text_settings(id,text_policy) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET text_policy=excluded.text_policy",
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
        db.execute("DELETE FROM source_text_settings WHERE source_id=?", (source_id,))
    else:
        db.execute(
            "INSERT INTO source_text_settings(source_id,text_policy) VALUES(?,?) ON CONFLICT(source_id) DO UPDATE SET text_policy=excluded.text_policy",
            (source_id, json.dumps(validate(policy))),
        )
