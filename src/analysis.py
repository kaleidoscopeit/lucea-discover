"""Asynchronous, read-only inventory of a selected source."""

import os
import stat
import threading
from pathlib import Path

from core import resolve_directory


class Inventory:
    def __init__(self, root, relative):
        self.directory = resolve_directory(root, relative)
        self.path = str(self.directory.relative_to(Path(root).resolve()))
        self.lock = threading.Lock()
        self.cancelled = threading.Event()
        self.status = "running"
        self.files = 0
        self.bytes = 0
        self.errors = 0
        self.skipped_links = 0
        self.types = {}

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def snapshot(self):
        with self.lock:
            entries = sorted(
                ({"extension": k, "count": v[0], "bytes": v[1]} for k, v in self.types.items()),
                key=lambda x: (-x["count"], x["extension"]),
            )
            return {
                "path": self.path,
                "status": self.status,
                "files": self.files,
                "bytes": self.bytes,
                "errors": self.errors,
                "skipped_links": self.skipped_links,
                "types": entries,
            }

    def _run(self):
        def error(_):
            with self.lock:
                self.errors += 1

        try:
            for current, dirs, names in os.walk(
                self.directory, topdown=True, followlinks=False, onerror=error
            ):
                if self.cancelled.is_set():
                    break
                retained = []
                for name in dirs:
                    if (Path(current) / name).is_symlink():
                        with self.lock:
                            self.skipped_links += 1
                    else:
                        retained.append(name)
                dirs[:] = retained
                for name in names:
                    if self.cancelled.is_set():
                        break
                    path = Path(current) / name
                    try:
                        info = path.stat(follow_symlinks=False)
                        if stat.S_ISLNK(info.st_mode):
                            with self.lock:
                                self.skipped_links += 1
                            continue
                        if not stat.S_ISREG(info.st_mode):
                            continue
                        ext = path.suffix[1:].lower() or ""
                        with self.lock:
                            self.files += 1
                            self.bytes += info.st_size
                            count, size = self.types.get(ext, (0, 0))
                            self.types[ext] = (count + 1, size + info.st_size)
                    except OSError:
                        error(None)
            with self.lock:
                self.status = (
                    "cancelled" if self.cancelled.is_set() else ("partial" if self.errors else "done")
                )
        except Exception:  # noqa: BLE001 - the background thread must signal a terminal state
            with self.lock:
                self.status = "failed"
