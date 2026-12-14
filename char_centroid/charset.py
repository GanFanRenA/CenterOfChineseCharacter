"""Charset handling: default Han set and optional charset file."""
from __future__ import annotations

import unicodedata


def default_han_codepoints(mapped_codepoints):
    """All CJK UNIFIED IDEOGRAPH codepoints plus U+3007, sorted ascending."""
    result = []
    for cp in mapped_codepoints:
        if cp == 0x3007:
            result.append(cp)
            continue
        name = unicodedata.name(chr(cp), "")
        if name.startswith("CJK UNIFIED IDEOGRAPH"):
            result.append(cp)
    return sorted(result)


def read_charset_file(path):
    """Read a UTF-8 file with exactly one character per line (blank lines skipped).

    Duplicates are removed, preserving first occurrence order.
    """
    chars = []
    seen = set()
    with open(path, "r", encoding="utf-8-sig") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.rstrip("\r\n")
            if not line:
                continue
            if len(line) != 1:
                raise ValueError(
                    f"{path}: line {lineno} must contain exactly one character "
                    f"(got {len(line)} code points)"
                )
            if line not in seen:
                seen.add(line)
                chars.append(line)
    return chars
