"""Read-only inspection of a source's published local search index."""

from pathlib import Path

from app_errors import AppError

from .extraction import TEXT_EXTENSIONS
from .search_query import parse_query

PAGE_SIZE = 50
TEXT_PAGE_SIZE = 12000


class RevisionChanged(AppError):
    pass


def source(db, source_id, revision=None):
    row = db.execute(
        """SELECT s.id,s.name,s.path,s.published,s.index_revision,j.completed_at AS indexed_at
        FROM sources s LEFT JOIN jobs j ON j.id=s.index_revision AND j.source_id=s.id AND j.state='done'
        WHERE s.id=?""",
        (source_id,),
    ).fetchone()
    if row is None:
        raise AppError("SOURCE_NOT_FOUND")
    if revision is not None and row["index_revision"] != revision:
        raise RevisionChanged("SOURCE_INDEX_CHANGED")
    return row


def list_documents(db, source_id, view, query, page):
    if view not in ("all", "text", "name_only", "issues") or len(query) > 200 or page < 0 or page > 1000000:
        raise AppError("DOCUMENT_FILTERS_INVALID")
    src = source(db, source_id)
    # Group on the covering (source_id, extraction) index once for all four tabs.
    counts = dict(
        db.execute(
            """SELECT extraction,count(*) FROM lucea_documents
                                WHERE source_id=? GROUP BY extraction""",
            (source_id,),
        )
    )
    total = sum(counts.values())
    text = counts.get("text", 0) + counts.get("text_detected", 0)
    summary = {
        "total": total,
        "text": text,
        "name_only": total - text,
        "issues": total - counts.get("text", 0) - counts.get("metadata", 0),
    }
    conditions = {
        "all": "1=1",
        "text": "extraction IN ('text','text_detected')",
        "name_only": "extraction NOT IN ('text','text_detected')",
        "issues": "extraction NOT IN ('text','metadata')",
    }
    where = f"source_id=? AND {conditions[view]}"
    args = (source_id,)
    if query:
        # Keep Unicode case folding off the common unfiltered pagination path.
        db.create_function("lucea_casefold", 1, str.casefold, deterministic=True)
        where += " AND instr(lucea_casefold(path),?)>0"
        args += (query.casefold(),)
        count = db.execute(f"SELECT COUNT(*) FROM lucea_documents WHERE {where}", args).fetchone()[0]
    else:
        count = summary["total" if view == "all" else view]
    rows = db.execute(
        f"""SELECT id,path,size,extraction,detected_encoding,encoding_confidence
        FROM lucea_documents WHERE {where} ORDER BY path COLLATE NOCASE,id LIMIT ? OFFSET ?""",
        (*args, PAGE_SIZE, page * PAGE_SIZE),
    ).fetchall()
    return {
        "source": dict(src),
        "summary": summary,
        "documents": [dict(row) for row in rows],
        "total": count,
        "page": page,
        "page_size": PAGE_SIZE,
    }


def document(db, source_id, document_id, revision, offset):
    if offset < 0 or offset > 2147483647:
        raise AppError("DOCUMENT_OFFSET_INVALID")
    src = source(db, source_id, revision)
    if not src["published"]:
        raise AppError("SOURCE_INDEX_UNPUBLISHED")
    row = db.execute(
        """SELECT d.id,d.path,d.size,d.mtime_ns,d.extraction,d.extractor_version,
               d.text_encoding,d.detected_encoding,d.encoding_confidence,d.encoding_method,
               length(coalesce(f.body,'')) AS text_length, substr(coalesce(f.body,''),?,?) AS text_chunk
        FROM lucea_documents d LEFT JOIN lucea_fts f ON f.rowid=d.id
        WHERE d.id=? AND d.source_id=?""",
        (offset + 1, TEXT_PAGE_SIZE, document_id, source_id),
    ).fetchone()
    if row is None:
        raise AppError("DOCUMENT_NOT_FOUND")
    result = dict(row)
    result["text_offset"] = offset
    result["text_page_size"] = TEXT_PAGE_SIZE
    ext = Path(row["path"]).suffix.lower()
    result["extractor"] = "MuPDF" if ext == ".pdf" else ("text" if ext in TEXT_EXTENSIONS else None)
    return src, result


def verify(db, source_id, document_id, revision, query):
    source(db, source_id, revision)
    match = parse_query(query)
    if not db.execute(
        "SELECT 1 FROM lucea_documents WHERE id=? AND source_id=?", (document_id, source_id)
    ).fetchone():
        raise AppError("DOCUMENT_NOT_FOUND")

    def contains(expr):
        return bool(
            db.execute(
                "SELECT 1 FROM lucea_fts WHERE lucea_fts MATCH ? AND rowid=?", (expr, document_id)
            ).fetchone()
        )

    return {
        "match": contains(match),
        "name_match": contains("name : (" + match + ")"),
        "body_match": contains("body : (" + match + ")"),
    }
