"""Conservative per-file fallback after strict decoding fails."""

import codecs

import chardet

SAMPLE_BYTES = 256 * 1024
MIN_CONFIDENCE = 0.70


def detect(raw):
    details = {"detected_encoding": None, "encoding_confidence": None, "encoding_method": "detected"}
    # A very short unmarked sequence rarely contains enough evidence for a reliable guess.
    markers = (
        codecs.BOM_UTF8,
        codecs.BOM_UTF16_LE,
        codecs.BOM_UTF16_BE,
        codecs.BOM_UTF32_LE,
        codecs.BOM_UTF32_BE,
    )
    if len(raw) < 16 and not raw.startswith(markers):
        return "", "encoding_uncertain", details
    guess = chardet.detect(raw[:SAMPLE_BYTES])
    name = guess.get("encoding")
    score = guess.get("confidence")
    if not isinstance(name, str) or not isinstance(score, (float, int)) or not 0 <= score <= 1:
        return "", "encoding_uncertain", details
    try:
        name = codecs.lookup(name).name
        # Some codec aliases represent binary transforms, not byte-to-text encodings.
        b"".decode(name)
    except (LookupError, TypeError):
        return "", "encoding_uncertain", details
    details.update(detected_encoding=name, encoding_confidence=float(score))
    if score < MIN_CONFIDENCE:
        return "", "encoding_uncertain", details
    try:
        text = raw.decode(name, errors="strict")
    except (UnicodeError, LookupError, TypeError):
        return "", "encoding_uncertain", details
    # Do not silently classify content with numerous binary control characters as text.
    controls = sum(
        1 for char in text if (ord(char) < 32 and char not in "\n\r\t\f") or 0x7F <= ord(char) <= 0x9F
    )
    if controls > max(1, len(text) // 100):
        return "", "encoding_uncertain", details
    return text, "text_detected", details
