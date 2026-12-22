"""HTTP boundary for the Lucea Discover GUI."""

import json
import mimetypes
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from functools import partial
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from analysis import Inventory
from app_errors import AppError, error_response
from core import (
    add_source,
    connect_db,
    enqueue_index,
    normalize_extensions,
    password_hash,
    password_matches,
    remove_source,
    request_retired_cleanup,
    resolve_directory,
    update_source,
)
from diagnostics import set_enabled as set_diagnostics
from diagnostics import status as diagnostics_status
from files import open_regular
from lucea_engine.documents import RevisionChanged, document, list_documents, verify
from lucea_engine.local import search_sources
from lucea_engine.pdf_policy import get_default, save_default
from lucea_engine.status import dashboard
from lucea_engine.text_policy import get_default as get_text_default
from lucea_engine.text_policy import save_default as save_text_default
from session_store import add as add_session
from session_store import file_token
from session_store import remove as remove_session
from version_info import (
    ENGINE_VERSION,
    LOCAL_AGENT_VERSION,
    TEXT_EXTRACTOR_VERSION,
    pdf_versions,
)
from version_info import revision as build_revision


def _reply(handler, status, obj, cookie=None):
    if status >= 400 and isinstance(obj, dict):
        code = obj.get("error_code", "OPERATION_FAILED")
        obj = {"error_code": code, "error_params": obj.get("error_params", {})}
    data = json.dumps(obj, ensure_ascii=False).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("X-Content-Type-Options", "nosniff")
    if cookie:
        handler.send_header("Set-Cookie", cookie)
    handler.end_headers()
    handler.wfile.write(data)


def text(data, key, limit=1024):
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > limit:
        raise AppError("REQUEST_FIELD_INVALID")
    return value


def _read_json(handler):
    if handler.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise AppError("REQUEST_FORMAT_INVALID")
    length = int(handler.headers.get("Content-Length", "0"))
    if not 0 < length <= 8192:
        raise AppError("REQUEST_INVALID")
    data = json.loads(handler.rfile.read(length))
    if not isinstance(data, dict):
        raise AppError("REQUEST_INVALID")
    return data


def _initialized(db):
    return bool(db.execute("SELECT EXISTS(SELECT 1 FROM users)").fetchone()[0])


def _login(db, sessions, data, reply):
    username, password = text(data, "username", 80).strip(), text(data, "password", 1024)
    created = False
    if not _initialized(db):
        # Recheck after acquiring the write lock. Another initial
        # request may have created the administrator meanwhile.
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not _initialized(db):
                if not username:
                    raise AppError("AUTH_USERNAME_REQUIRED")
                db.execute(
                    "INSERT INTO users(username,password) VALUES (?,?)", (username, password_hash(password))
                )
                created = True
    if not created:
        user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if not user or not password_matches(password, user["password"]):
            return reply(403, {"error_code": "AUTH_INVALID_CREDENTIALS"})
    token = secrets.token_urlsafe(32)
    new_session = {"csrf": secrets.token_urlsafe(32), "expires": time.time() + 3600}
    add_session(sessions, token, new_session)
    reply(
        200, {"csrf": new_session["csrf"]}, f"lucea={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=3600"
    )


def _change_source(route, db, root, data):
    if route != "/api/sources":
        source_id = data.get("id")
        if type(source_id) is not int or source_id < 1:
            raise AppError("SOURCE_INVALID")
    if route in ("/api/sources", "/api/update"):
        name = text(data, "name", 120).strip()
        if not name:
            raise AppError("SOURCE_NAME_REQUIRED")
        extensions = normalize_extensions(text(data, "extensions"))
        overrides = {key: data[key] for key in ("pdf_policy", "text_policy") if key in data}
        if route == "/api/sources":
            directory = resolve_directory(root, text(data, "path"))
            source_id = add_source(
                db, name, str(directory.relative_to(root.resolve())), extensions, **overrides
            )
            return 201, {"id": source_id}
        update_source(db, source_id, name, extensions, **overrides)
    elif route == "/api/scan":
        with db:
            db.execute("BEGIN IMMEDIATE")
            enqueue_index(db, source_id)
    elif route == "/api/approve-scan":
        job_id = data.get("job_id")
        if type(job_id) is not int or job_id < 1:
            raise AppError("REQUEST_INVALID")
        with db:
            result = db.execute(
                "UPDATE pending_scans SET approved=1 WHERE source_id=? AND job_id=? AND approved=0",
                (source_id, job_id),
            )
            if not result.rowcount:
                raise AppError("SCAN_APPROVAL_EXPIRED")
    elif route == "/api/remove":
        purge = data.get("purge", False)
        if type(purge) is not bool:
            raise AppError("REQUEST_OPTION_INVALID")
        remove_source(db, source_id, purge=purge)
    elif route == "/api/cleanup-retired":
        request_retired_cleanup(db, source_id)
    return 200, {"ok": True}


def _browse(root, path):
    directory = resolve_directory(root, path)
    base = root.resolve()
    relative = directory.relative_to(base)
    folders = [
        {"name": entry.name, "path": str(entry.relative_to(base))}
        for entry in directory.iterdir()
        if not entry.is_symlink() and entry.is_dir()
    ]
    folders.sort(key=lambda item: item["name"].casefold())
    return {
        "path": str(relative),
        "parent": str(relative.parent) if relative.parts else None,
        "folders": folders,
    }


def _post(route, db, root, sessions, session, data, reply):
    if route == "/api/diagnostics":
        enabled = data.get("enabled")
        if type(enabled) is not bool:
            raise AppError("REQUEST_OPTION_INVALID")
        return reply(200, set_diagnostics(db, enabled))
    if route == "/api/browse":
        try:
            result = _browse(root, text(data, "path"))
        except (ValueError, OSError):
            raise AppError("FOLDER_INACCESSIBLE") from None
        return reply(200, result)
    if route == "/api/logout":
        remove_session(sessions, session)
        return reply(200, {"ok": True}, "lucea=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0")
    if route == "/api/inventory/start":
        current = session.get("inventory")
        if current and current.snapshot()["status"] == "running":
            return reply(409, {"error_code": "INVENTORY_ALREADY_ACTIVE"})
        inventory = Inventory(root, text(data, "path"))
        session["inventory"] = inventory
        inventory.start()
        return reply(202, inventory.snapshot())
    if route == "/api/inventory/cancel":
        inventory = session.get("inventory")
        if not inventory:
            return reply(404, {"error_code": "INVENTORY_INACTIVE"})
        inventory.cancelled.set()
        return reply(200, inventory.snapshot())
    if route == "/api/local-agent/policies":
        # Validation and writes share a transaction so either both policies change or neither does.
        with db:
            save_default(db, data.get("pdf_policy"))
            save_text_default(db, data.get("text_policy"))
        return reply(200, {"ok": True})
    if route in (
        "/api/sources",
        "/api/update",
        "/api/scan",
        "/api/approve-scan",
        "/api/remove",
        "/api/cleanup-retired",
    ):
        return reply(*_change_source(route, db, root, data))
    reply(404, {"error_code": "RESOURCE_NOT_FOUND"})


def _documents(route, db, session, params):
    source_id = int(params.get("source", [""])[0])
    if source_id < 1:
        raise AppError("SOURCE_INVALID")
    # All reads in a response observe the same published revision.
    db.execute("BEGIN")
    if route == "/api/documents":
        result = list_documents(
            db,
            source_id,
            params.get("filter", ["all"])[0],
            params.get("q", [""])[0],
            int(params.get("page", ["0"])[0]),
        )
    else:
        doc_id = int(params.get("id", [""])[0])
        revision = int(params.get("revision", [""])[0])
        if doc_id < 1 or revision < 0:
            raise AppError("DOCUMENT_INVALID")
        if route == "/api/document-match":
            result = verify(db, source_id, doc_id, revision, params.get("q", [""])[0])
        else:
            src, result = document(db, source_id, doc_id, revision, int(params.get("offset", ["0"])[0]))
            result["token"] = file_token(session, src, Path(result["path"]))
    return result


def _file(handler, db, root, session, params, reply):
    token = params.get("token", [""])[0]
    record = session.get("files", {}).get(token)
    if not record:
        return reply(404, {"error_code": "SEARCH_RESULT_UNAVAILABLE"})
    source = db.execute(
        """SELECT s.* FROM sources s
        WHERE s.id=? AND s.index_revision=? AND s.published=1 """,
        (record["source_id"], record["revision"]),
    ).fetchone()
    if not source:
        return reply(404, {"error_code": "SOURCE_UNAVAILABLE"})
    try:
        with open_regular(root, source["path"], record["path"], record["filename"]) as file:
            size = os.fstat(file.fileno()).st_size
            mime = mimetypes.guess_type(record["filename"])[0] or "application/octet-stream"
            extension = Path(record["filename"]).suffix.lower()
            if extension in {".txt", ".log", ".md", ".csv"}:
                charset = "utf-8"
                rel = str(Path(record["path"]) / record["filename"])
                row = db.execute(
                    "SELECT detected_encoding FROM lucea_documents WHERE source_id=? AND path=?",
                    (source["id"], rel),
                ).fetchone()
                if (
                    row
                    and row["detected_encoding"]
                    and re.fullmatch(r"[A-Za-z0-9._-]+", row["detected_encoding"])
                ):
                    charset = {"utf-8-sig": "utf-8", "iso8859-1": "iso-8859-1"}.get(
                        row["detected_encoding"], row["detected_encoding"]
                    )
                mime = "text/plain; charset=" + charset
            safe_images = {"image/jpeg", "image/png", "image/gif", "image/webp"}
            inline = params.get("view", [""])[0] == "1" and (
                mime in safe_images or mime == "application/pdf" or mime.startswith("text/plain")
            )
            handler.send_response(200)
            handler.send_header("Content-Type", mime if inline else "application/octet-stream")
            handler.send_header("Content-Length", str(size))
            handler.send_header(
                "Content-Disposition",
                ("inline" if inline else "attachment")
                + "; filename*=UTF-8''"
                + quote(record["filename"], safe=""),
            )
            handler.send_header(
                "Content-Security-Policy",
                "default-src 'none'"
                if inline and mime == "application/pdf"
                else "sandbox; default-src 'none'",
            )
            handler.send_header("X-Content-Type-Options", "nosniff")
            handler.send_header("Cache-Control", "no-store")
            handler.end_headers()
            while chunk := file.read(65536):
                handler.wfile.write(chunk)
    except (ConnectionError, TimeoutError):
        return
    except (OSError, ValueError):
        reply(404, {"error_code": "FILE_UNAVAILABLE"})
    return


def excerpt_parts(value):
    """Split FTS markers into text spans. Document text is never interpreted as HTML."""
    marked = False
    for part in re.split(r"([\x01\x02])", value or ""):
        if part in ("\x01", "\x02"):
            marked = part == "\x01"
        elif part:
            yield {"text": part, "marked": marked}


def _search(db, session, params):
    source_param = params.get("source", [""])[0]
    filters = {
        "source": int(source_param) if source_param else None,
        "extensions": params.get("extensions", [""])[0],
        "folder": params.get("folder", [""])[0],
        "date_from": params.get("date_from", [""])[0],
        "date_to": params.get("date_to", [""])[0],
        "offset_from": int(params.get("offset_from", ["0"])[0]),
        "offset_to": int(params.get("offset_to", ["0"])[0]),
    }
    rows, unavailable = search_sources(db, params.get("q", [""])[0], filters)
    results = []
    for row in rows:
        path = Path(row["document_path"])
        parts = list(excerpt_parts(row["excerpt"]))
        results.append(
            {
                "source": row["name"],
                "path": str(Path(row["path"]) / path),
                "name": path.stem,
                "extension": path.suffix[1:],
                "excerpt_parts": parts,
                "token": file_token(session, row, path),
            }
        )
    return {"hits": results, "unavailable": unavailable}


def _get(handler, route, db, root, session, params, reply):
    if route == "/api/capabilities":
        return reply(
            200,
            {
                "engine": "Lucea Engine",
                "engine_id": "local",
                "version": ENGINE_VERSION,
                "revision": build_revision(),
                "schema_version": None,
                "text": True,
                "semantic": False,
                "notification": False,
                "delegation": False,
                "remote_agents": False,
                "extractors": ["pdf", "txt", "md", "csv", "log", "json", "xml", "html"],
                "other_files": "name_only",
            },
        )
    if route == "/api/local-agent":
        return reply(
            200,
            {
                "name": "Local",
                "default": True,
                "version": LOCAL_AGENT_VERSION,
                "text_extractor_version": TEXT_EXTRACTOR_VERSION,
                "pdf_versions": pdf_versions(),
                "pdf_policy": get_default(db),
                "text_policy": get_text_default(db),
                "diagnostics": diagnostics_status(db),
            },
        )
    if route == "/api/inventory":
        inventory = session.get("inventory")
        if not inventory:
            return reply(404, {"error_code": "INVENTORY_UNAVAILABLE"})
        return reply(200, inventory.snapshot())
    if route == "/api/file":
        return _file(handler, db, root, session, params, reply)
    if route == "/api/sources":
        with db:
            result = dashboard(db)
    elif route in ("/api/documents", "/api/document", "/api/document-match"):
        with db:
            result = _documents(route, db, session, params)
    elif route == "/api/search":
        result = _search(db, session, params)
    else:
        return reply(404, {"error_code": "RESOURCE_NOT_FOUND"})
    reply(200, result)


def handle(handler, root, db_path, sessions):
    """Authenticate and check CSRF before dispatching any protected operation."""
    url = urlsplit(handler.path)
    reply = partial(_reply, handler)
    session = handler.session()
    with closing(connect_db(db_path)) as db:
        try:
            if handler.command == "POST":
                try:
                    data = _read_json(handler)
                except AppError:
                    raise
                except ValueError:
                    return reply(400, {"error_code": "REQUEST_INVALID"})
                if url.path == "/api/login":
                    return _login(db, sessions, data, reply)
                if not session or not secrets.compare_digest(
                    handler.headers.get("X-CSRF-Token", ""), session["csrf"]
                ):
                    return reply(403, {"error_code": "AUTH_SESSION_INVALID"})
                return _post(url.path, db, root, sessions, session, data, reply)
            if handler.command != "GET":
                return reply(404, {"error_code": "RESOURCE_NOT_FOUND"})
            if url.path == "/api/session":
                return reply(
                    200,
                    {
                        "authenticated": bool(session),
                        "initialized": _initialized(db),
                        "csrf": session["csrf"] if session else None,
                    },
                )
            if not session:
                return reply(401, {"error_code": "AUTH_REQUIRED"})
            return _get(
                handler, url.path, db, root, session, parse_qs(url.query, keep_blank_values=True), reply
            )
        except RevisionChanged as error:
            reply(409, error_response(error))
        except (ConnectionError, TimeoutError):
            # A client can close the connection while downloading an original.
            return
        except (ValueError, sqlite3.Error, OSError) as error:
            reply(400, error_response(error))
