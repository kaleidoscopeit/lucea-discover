"""Parse PDFs on a private socket. Each request and JSON reply has an 8-byte length prefix."""

import json
import socket
import struct
import sys

import pymupdf

MAX_TEXT_BYTES = 8 * 1024 * 1024
MAX_PAGES = 2000


def parse(data):
    try:
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                return {"status": "pdf_encrypted", "text": ""}
            if document.page_count > MAX_PAGES:
                return {"status": "pdf_page_limit", "text": ""}
            pages = []
            size = 0
            for page in document:
                # Preserve MuPDF's reading order and join words hyphenated at line breaks.
                text = page.get_text(
                    "text", sort=False, flags=pymupdf.TEXTFLAGS_TEXT | pymupdf.TEXT_DEHYPHENATE
                )
                size += len(text.encode("utf-8"))
                if size > MAX_TEXT_BYTES:
                    return {"status": "pdf_text_limit", "text": ""}
                pages.append(text)
            text = "\n".join(pages)
            return {"status": "text" if text.strip() else "pdf_no_text", "text": text}
    except (pymupdf.FileDataError, pymupdf.EmptyFileError):
        return {"status": "pdf_invalid", "text": ""}
    except Exception:  # noqa: BLE001 - isolate parser failures to the current document
        # Do not log paths, document content or third-party error details.
        return {"status": "pdf_error", "text": ""}


def serve(fd):
    def receive(sock, size):
        data = bytearray()
        while len(data) < size:
            chunk = sock.recv(min(65536, size - len(data)))
            if not chunk:
                return None
            data.extend(chunk)
        return bytes(data)

    with socket.socket(fileno=fd) as sock:
        while True:
            header = receive(sock, 8)
            if header is None:
                return
            length = struct.unpack("!Q", header)[0]
            # The parent validates the configured per-source limit, bounded at 512 MiB.
            if length > 512 * 1024 * 1024:
                return
            data = receive(sock, length)
            if data is None:
                return
            result = json.dumps(parse(data), ensure_ascii=False).encode("utf-8")
            sock.sendall(struct.pack("!Q", len(result)) + result)


if __name__ == "__main__":
    serve(int(sys.argv[1]))
