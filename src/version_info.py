"""Component identities and versions for the current distribution."""

import os
from functools import lru_cache

ENGINE_VERSION = "0.1.0"
LOCAL_AGENT_VERSION = "0.1.0"
TEXT_EXTRACTOR_VERSION = "0.1.0"


def revision():
    return os.environ.get("LUCEA_BUILD_REVISION") or None


@lru_cache(maxsize=1)
def pdf_versions():
    try:
        import pymupdf

        return {"pymupdf": str(pymupdf.VersionBind), "mupdf": str(pymupdf.VersionFitz)}
    except (ImportError, AttributeError, OSError):
        return {"pymupdf": None, "mupdf": None}
