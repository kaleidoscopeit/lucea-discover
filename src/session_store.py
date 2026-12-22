"""Synchronize access to in-memory sessions and release expired state."""

import secrets
import threading
import time

_lock = threading.RLock()


def _cancel(session):
    inventory = session.get("inventory")
    if inventory:
        inventory.cancelled.set()


def get(sessions, token):
    with _lock:
        session = sessions.get(token)
        if session and session["expires"] <= time.time():
            sessions.pop(token, None)
            _cancel(session)
            return None
        return session


def add(sessions, token, session):
    with _lock:
        sessions[token] = session


def remove(sessions, session):
    with _lock:
        for token, value in list(sessions.items()):
            if value is session:
                sessions.pop(token, None)
                break
        session["expires"] = 0
        _cancel(session)


def prune(sessions):
    with _lock:
        now = time.time()
        expired = [token for token, session in sessions.items() if session["expires"] <= now]
        for token in expired:
            session = sessions.pop(token)
            _cancel(session)


def run_reaper(sessions, interval=60):
    while True:
        time.sleep(interval)
        prune(sessions)


def file_token(session, source, path):
    """Bound memory per session and keep links from recent searches in other tabs."""

    token = secrets.token_urlsafe(24)
    with _lock:
        files = session.setdefault("files", {})
        if len(files) >= 500:
            del files[next(iter(files))]
        files[token] = {
            "source_id": source["id"],
            "revision": source["index_revision"],
            "path": str(path.parent),
            "filename": path.name,
        }
    return token
