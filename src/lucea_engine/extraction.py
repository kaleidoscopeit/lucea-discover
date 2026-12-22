"""Extract a single document under the policies selected for this scan."""

import os

from files import open_regular

TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".log", ".json", ".xml", ".html"}
PDF_EXTRACTOR_VERSION = 2


def signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def decode_text(raw, policy):
    encoding = policy["encoding"]
    try:
        return raw.decode(encoding), "text", {"detected_encoding": encoding, "encoding_method": "configured"}
    except UnicodeError:
        if policy["auto_detect"]:
            from .text_detect import detect

            return detect(raw)
        return "", "unsupported_encoding", {"encoding_method": "configured"}


def extract(root, relative, expected, suffix, pdf_process, text_policy):
    """Abort the scan if the file changes between traversal and extraction."""
    with open_regular(root, relative) as stream:
        info = os.fstat(stream.fileno())
        if signature(info) != expected:
            raise OSError("Document changed during scan")
        if suffix not in TEXT_EXTENSIONS and suffix != ".pdf":
            return "", "metadata", {}
        policy = pdf_process.policy if suffix == ".pdf" else text_policy
        limit = policy["max_file_mb"] * 1024 * 1024
        if info.st_size > limit:
            return "", "too_large", {}
        raw = stream.read(limit + 1)
        if signature(os.fstat(stream.fileno())) != expected:
            raise OSError("Document changed while reading")
    if suffix == ".pdf":
        text, status = pdf_process.parse(raw)
        return text, status, {}
    return decode_text(raw, text_policy)
