"""Unicode scalar selections and coverage reporting."""

import re
from itertools import groupby

LATIN_RANGES = "U+0020-024F,U+2000-206F,U+20A0-20CF"
PRESETS = {"latin": LATIN_RANGES}
UNICODE_TOKEN = re.compile(r"(?:U\+)?([0-9A-F]{1,6})(?:-(?:U\+)?([0-9A-F]{1,6}))?", re.I)


def parse_unicodes(value: str) -> set[int]:
    selected = set()
    for token in re.split(r"[,\s]+", value.strip()):
        match = UNICODE_TOKEN.fullmatch(token)
        if match is None:
            raise ValueError(f"Invalid Unicode selection: {token!r}. Use U+0041 or U+0020-007E.")
        start = int(match[1], 16)
        end = int(match[2] or match[1], 16)
        if start > end or end > 0x10FFFF or start <= 0xDFFF and end >= 0xD800:
            raise ValueError(f"Not a range of Unicode scalar values: {token!r}.")
        selected.update(range(start, end + 1))
    return selected


def unicode_ranges(codepoints: set[int]) -> list[str]:
    ranges = []
    for _, run in groupby(enumerate(sorted(codepoints)), key=lambda pair: pair[1] - pair[0]):
        points = [point for _, point in run]
        first, last = points[0], points[-1]
        ranges.append(f"U+{first:04X}" if last == first else f"U+{first:04X}-{last:04X}")
    return ranges


def coverage_report(mapped: set[int], requested: set[int] | None) -> dict:
    if requested is None:
        return {"status": "not_checked", "mapped_count": len(mapped)}
    missing = requested - mapped
    return {
        "status": "fail" if missing else "pass",
        "mapped_count": len(mapped),
        "requested_count": len(requested),
        "missing_count": len(missing),
        "missing_ranges": unicode_ranges(missing),
    }
