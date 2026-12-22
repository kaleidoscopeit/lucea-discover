"""One reusable isolated PDF process per scan, with bounded framed IPC."""

import json
import select
import socket
import struct
import subprocess
import sys
import time

MAX_REPLY = 64 * 1024 * 1024


class LimitExceeded(Exception):
    pass


class PdfProcess:
    def __init__(self, policy):
        self.policy = policy
        self.proc = None
        self.sock = None
        self.completed = 0

    def close(self):
        if self.sock:
            self.sock.close()
            self.sock = None
        if self.proc:
            if self.proc.poll() is None:
                self.proc.kill()
            self.proc.wait()
            self.proc = None
        self.completed = 0

    def rss_mb(self):
        try:
            with open(f"/proc/{self.proc.pid}/status") as status:
                for line in status:
                    if line.startswith("VmRSS:"):
                        return int(line.split()[1]) / 1024
        except (OSError, ValueError, AttributeError):
            pass
        return None

    def start(self):
        parent, child = socket.socketpair()
        try:
            self.proc = subprocess.Popen(
                [sys.executable, "-m", "lucea_engine.pdf_worker", str(child.fileno())],
                pass_fds=(child.fileno(),),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            parent.close()
            child.close()
            raise
        child.close()
        parent.setblocking(False)
        self.sock = parent

    def wait(self, reading, deadline):
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError()
            if self.proc.poll() is not None:
                raise OSError("PDF worker exited")
            rss = self.rss_mb() if self.policy["max_memory_mb"] else None
            if self.policy["max_memory_mb"] and rss is None:
                raise OSError("PDF memory usage unavailable")
            if self.policy["max_memory_mb"] and rss is not None and rss > self.policy["max_memory_mb"]:
                raise LimitExceeded()
            r, w, _ = select.select(
                [self.sock] if reading else [], [] if reading else [self.sock], [], min(0.1, remaining)
            )
            if r or w:
                return

    def send(self, data, deadline):
        view = memoryview(data)
        while view:
            self.wait(False, deadline)
            try:
                sent = self.sock.send(view)
            except BlockingIOError:
                continue
            if not sent:
                raise OSError("PDF worker disconnected")
            view = view[sent:]

    def receive(self, size, deadline):
        data = bytearray()
        while len(data) < size:
            self.wait(True, deadline)
            try:
                chunk = self.sock.recv(min(65536, size - len(data)))
            except BlockingIOError:
                continue
            if not chunk:
                raise OSError("Incomplete PDF reply")
            data.extend(chunk)
        return bytes(data)

    def parse(self, raw):
        try:
            if self.proc is None:
                self.start()
            deadline = time.monotonic() + self.policy["timeout_seconds"]
            self.send(struct.pack("!Q", len(raw)), deadline)
            self.send(raw, deadline)
            length = struct.unpack("!Q", self.receive(8, deadline))[0]
            if length > MAX_REPLY:
                raise ValueError("PDF reply too large")
            result = json.loads(self.receive(length, deadline))
            if (
                not isinstance(result, dict)
                or result.get("status")
                not in {
                    "text",
                    "pdf_encrypted",
                    "pdf_page_limit",
                    "pdf_text_limit",
                    "pdf_no_text",
                    "pdf_invalid",
                    "pdf_error",
                }
                or not isinstance(result.get("text"), str)
            ):
                raise ValueError("Invalid PDF reply")
            self.completed += 1
            rss = self.rss_mb()
            if self.completed >= self.policy["max_documents"] or (
                self.policy["recycle_mb"] and rss is not None and rss > self.policy["recycle_mb"]
            ):
                self.close()
            return result["text"], result["status"]
        except TimeoutError:
            self.close()
            return "", "pdf_timeout"
        except LimitExceeded:
            self.close()
            return "", "pdf_memory_limit"
        except (OSError, ValueError):
            self.close()
            return "", "pdf_error"
