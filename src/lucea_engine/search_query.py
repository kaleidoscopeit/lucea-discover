"""Bounded text-query parser and search filters for local SQLite FTS."""

import calendar
import re
from datetime import date, timedelta
from pathlib import PurePosixPath

from app_errors import AppError
from core import normalize_extensions

MAX_QUERY_LENGTH = 200


def _phrase(query, start):
    end = query.find('"', start + 1)
    if end < 0:
        raise AppError("SEARCH_PHRASE_UNCLOSED")
    if not re.search(r"\w", query[start + 1 : end]):
        raise AppError("SEARCH_PHRASE_EMPTY")
    if query.startswith("*", end + 1):
        raise AppError("SEARCH_WILDCARD_INVALID")
    return query[start : end + 1], end + 1


def parse_query(query):
    """Quote user terms for FTS5. Each OR branch contains AND terms.

    Exclusions are applied to the combined expression, across every branch.
    """
    query = query.strip()
    if not query:
        raise AppError("SEARCH_TERM_REQUIRED")
    if len(query) > MAX_QUERY_LENGTH:
        raise AppError("SEARCH_QUERY_TOO_LONG", {"max": MAX_QUERY_LENGTH})
    groups = [[]]
    excluded = []
    i = 0
    after_and = False
    while i < len(query):
        if query[i].isspace():
            i += 1
            continue
        negative = False
        if query[i] == "-" and (i == 0 or query[i - 1].isspace()):
            negative = True
            i += 1
            if i >= len(query) or query[i].isspace():
                raise AppError("SEARCH_EXCLUSION_EMPTY")
            if after_and:
                raise AppError("SEARCH_AND_INCOMPLETE")
        if query[i] == '"':
            encoded, i = _phrase(query, i)
        else:
            match = re.match(r"\w+", query[i:], re.UNICODE)
            if not match:
                if negative:
                    raise AppError("SEARCH_EXCLUSION_EMPTY")
                if query[i] == "*":
                    raise AppError("SEARCH_WILDCARD_INVALID")
                i += 1
                continue
            term = match.group()
            i += len(term)
            if term == "OR" and not negative:
                if not groups[-1] or after_and:
                    raise AppError("SEARCH_OR_INVALID")
                groups.append([])
                continue
            if term == "AND" and not negative:
                if not groups[-1] or after_and:
                    raise AppError("SEARCH_AND_INVALID")
                after_and = True
                continue
            encoded = '"' + term + '"'
            if i < len(query) and query[i] == "*":
                encoded += "*"
                i += 1
                if i < len(query) and (query[i].isalnum() or query[i] == "_"):
                    raise AppError("SEARCH_WILDCARD_MISPLACED")
        if negative:
            excluded.append(encoded)
        else:
            groups[-1].append(encoded)
            after_and = False
    if after_and:
        raise AppError("SEARCH_AND_INCOMPLETE")
    if not groups[-1]:
        raise AppError("SEARCH_TERM_REQUIRED")
    expression = " OR ".join("(" + " AND ".join(group) + ")" for group in groups)
    if excluded:
        expression = "(" + expression + ") NOT (" + " OR ".join(excluded) + ")"
    return expression


def normalize_filters(filters):
    filters = filters or {}
    out = {}
    source = filters.get("source")
    if source not in (None, ""):
        if type(source) is not int or source < 1:
            raise AppError("SOURCE_INVALID")
        out["source"] = source
    extensions = filters.get("extensions", "")
    if not isinstance(extensions, str) or len(extensions) > 400:
        raise AppError("EXTENSIONS_INVALID")
    normalized = normalize_extensions(extensions)
    out["extensions"] = normalized.split(",") if normalized else []
    folder = filters.get("folder", "")
    if not isinstance(folder, str) or len(folder) > 1024:
        raise AppError("SEARCH_FOLDER_INVALID")
    path = PurePosixPath(folder.strip() or ".")
    if path.is_absolute() or ".." in path.parts:
        raise AppError("SEARCH_FOLDER_OUTSIDE_SOURCE")
    out["folder"] = "/".join(part for part in path.parts if part != ".")
    dates = []
    for key in ("date_from", "date_to"):
        value = filters.get(key, "")
        if not isinstance(value, str):
            raise AppError("SEARCH_DATE_INVALID") from None
        if not value:
            dates.append(None)
            continue
        try:
            day = date.fromisoformat(value)
            if day.isoformat() != value or not date(1970, 1, 1) <= day <= date(2262, 4, 10):
                raise ValueError()
        except ValueError:
            raise AppError("SEARCH_DATE_INVALID") from None
        dates.append(day)
    if dates[0] and dates[1] and dates[0] > dates[1]:
        raise AppError("SEARCH_DATE_RANGE_INVALID")
    offsets = []
    for key in ("offset_from", "offset_to"):
        value = filters.get(key, 0)
        if type(value) is not int or not -840 <= value <= 840:
            raise AppError("SEARCH_TIMEZONE_INVALID")
        offsets.append(value)
    # Offsets are browser getTimezoneOffset() values, including DST at each boundary.
    out["from_ns"] = (
        (calendar.timegm(dates[0].timetuple()) + offsets[0] * 60) * 1_000_000_000 if dates[0] else None
    )
    out["to_ns"] = (
        (calendar.timegm((dates[1] + timedelta(days=1)).timetuple()) + offsets[1] * 60) * 1_000_000_000
        if dates[1]
        else None
    )
    return out
