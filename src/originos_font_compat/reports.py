"""Font metadata, normalized metrics, and independent validation checks."""

import math
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from .coverage import coverage_report

BOX_FIELDS = ("xMin", "yMin", "xMax", "yMax")
HHEA_FIELDS = ("ascent", "descent", "lineGap")
OS2_FIELDS = ("sTypoAscender", "sTypoDescender", "sTypoLineGap", "usWinAscent", "usWinDescent")
REQUIRED_TABLES = {"head", "maxp", "cmap", "name", "hhea", "hmtx", "post"}
OUTLINE_TABLES = ("glyf", "CFF ", "CFF2")
FONT_SUFFIXES = {".otf", ".ttf"}


@contextmanager
def open_font(path: Path) -> Iterator[TTFont]:
    if path.suffix.lower() not in FONT_SUFFIXES:
        raise ValueError("Use an individual .ttf or .otf font.")
    with TTFont(path, lazy=True, checkChecksums=2, recalcTimestamp=False) as font:
        if font.flavor is not None:
            raise ValueError("Use an uncompressed TrueType or OpenType font.")
        outline_table(font)
        yield font


def outline_table(font: TTFont) -> str:
    outlines = [tag for tag in OUTLINE_TABLES if tag in font]
    if len(outlines) != 1:
        raise ValueError("Expected exactly one of the glyf, CFF, or CFF2 outline tables.")
    tag = outlines[0]
    if tag == "glyf":
        if font.sfntVersion not in ("\x00\x01\x00\x00", "true") or "loca" not in font:
            raise ValueError("TrueType outlines require a TrueType header and loca table.")
    elif font.sfntVersion != "OTTO":
        raise ValueError("CFF outlines require an OpenType CFF header.")
    return tag


def mapped_unicodes(font: TTFont) -> set[int]:
    missing_glyph = font.getGlyphOrder()[0]
    return {
        codepoint
        for subtable in font["cmap"].tables
        if subtable.isUnicode() and subtable.format != 14
        for codepoint, name in getattr(subtable, "cmap", {}).items()
        if name != missing_glyph
    }


def font_axes(font: TTFont) -> dict:
    if "fvar" not in font:
        return {}
    axes = {}
    for axis in font["fvar"].axes:
        values = (axis.minValue, axis.defaultValue, axis.maxValue)
        if (
            axis.axisTag in axes
            or not all(map(math.isfinite, values))
            or not values[0] <= values[1] <= values[2]
        ):
            raise ValueError(f"Invalid fvar axis definition: {axis.axisTag!r}.")
        axes[axis.axisTag] = {
            "name": font["name"].getDebugName(axis.axisNameID),
            "min": axis.minValue,
            "default": axis.defaultValue,
            "max": axis.maxValue,
        }
    if not axes:
        raise ValueError("The fvar table does not define any axes.")
    return axes


def _metric_values(font: TTFont) -> dict[str, int]:
    metrics = {
        f"{tag}.{field}": getattr(font[tag], field)
        for tag, fields in (("head", BOX_FIELDS), ("hhea", HHEA_FIELDS), ("OS/2", OS2_FIELDS))
        if tag in font
        for field in fields
    }
    metrics["head.height"] = metrics["head.yMax"] - metrics["head.yMin"]
    return metrics


def describe_font(font: TTFont) -> dict:
    names = font["name"]
    upm = font["head"].unitsPerEm
    metrics = _metric_values(font)
    os2 = font.get("OS/2")
    return {
        "family": names.getBestFamilyName(),
        "style": names.getBestSubFamilyName(),
        "full_name": names.getBestFullName(),
        "postscript_name": names.getDebugName(6),
        "version": names.getDebugName(5),
        "font_revision": font["head"].fontRevision,
        "outline": outline_table(font).strip(),
        "variable": "fvar" in font,
        "weight_class": os2.usWeightClass if os2 is not None else None,
        "width_class": os2.usWidthClass if os2 is not None else None,
        "units_per_em": upm,
        "unicode_count": len(mapped_unicodes(font)),
        "glyph_count": len(font.getGlyphOrder()),
        "axes": font_axes(font),
        "tables": sorted(set(font.keys()) - {"GlyphOrder"}),
        "table_presence": {tag: tag in font for tag in ("glyf", "fvar", "GPOS", "GSUB", "GDEF")},
        "metrics": metrics,
        "metrics_em": {name: value / upm for name, value in metrics.items()} if upm else {},
    }


def compare_fonts(before: dict, after: dict) -> dict:
    return {
        "glyph_delta": after["glyph_count"] - before["glyph_count"],
        "unicode_delta": after["unicode_count"] - before["unicode_count"],
        "metrics_delta_em": {
            name: value - before["metrics_em"][name]
            for name, value in after["metrics_em"].items()
            if name in before["metrics_em"]
        },
    }


def _check_structure(font: TTFont) -> None:
    missing = REQUIRED_TABLES - set(font.keys())
    if missing:
        raise ValueError(f"Missing required font tables: {', '.join(sorted(missing))}.")
    font.ensureDecompiled()
    order = font.getGlyphOrder()
    names = set(order)
    if not order or len(names) != len(order) or font["maxp"].numGlyphs != len(order):
        raise ValueError("Invalid glyph order or maxp glyph count.")
    if names != font["hmtx"].metrics.keys():
        raise ValueError("Horizontal metrics do not match the glyph order.")
    if ("vhea" in font) != ("vmtx" in font) or (
        "vmtx" in font and names != font["vmtx"].metrics.keys()
    ):
        raise ValueError("Vertical metrics tables do not match the glyph order.")
    for subtable in font["cmap"].tables:
        if subtable.format == 14:
            references = {
                name
                for entries in subtable.uvsDict.values()
                for _, name in entries
                if name is not None
            }
        else:
            references = set(getattr(subtable, "cmap", {}).values())
        if not references <= names:
            raise ValueError("The cmap table references undefined glyphs.")
    if "glyf" in font and len(font["loca"].locations) != len(order) + 1:
        raise ValueError("The loca table does not match the glyph order.")
    font_axes(font)


def _outline_bounds(font: TTFont) -> tuple | None:
    boxes = []
    if "glyf" in font:
        glyf = font["glyf"]
        done = set()
        for name in font.getGlyphOrder():
            glyph = glyf[name]
            if glyph.numberOfContours:
                glyph.recalcBounds(glyf, boundsDone=done)
                boxes.append(tuple(getattr(glyph, field) for field in BOX_FIELDS))
    else:
        glyphs = font.getGlyphSet()
        for glyph in glyphs.values():
            pen = BoundsPen(glyphs)
            glyph.draw(pen)
            if pen.bounds is not None:
                boxes.append(pen.bounds)
    if boxes:
        left, bottom, right, top = zip(*boxes, strict=True)
        return min(left), min(bottom), max(right), max(top)
    return None


def _measure(font: TTFont, bounds: tuple | None) -> list[str]:
    head, hhea = font["head"], font["hhea"]
    os2 = font.get("OS/2")
    issues = []
    if not 16 <= head.unitsPerEm <= 16384:
        issues.append("head.unitsPerEm is outside the OpenType range (16–16384).")
    if head.xMin > head.xMax or head.yMin > head.yMax:
        issues.append("head contains inverted outline bounds.")
    if hhea.ascent < 0 or hhea.descent > 0:
        issues.append("hhea ascent/descent signs are inconsistent with y-up metrics.")
    if os2 is not None and (os2.sTypoAscender < 0 or os2.sTypoDescender > 0):
        issues.append(
            "OS/2 typographic ascender/descender signs are inconsistent with y-up metrics."
        )
    declared = tuple(getattr(head, field) for field in BOX_FIELDS)
    if bounds is None:
        if "glyf" in font and any(declared):
            issues.append("An empty TrueType outline set must have zero head bounds.")
    elif "glyf" in font:
        if declared != bounds:
            issues.append(f"TrueType head bounds {declared} differ from outline bounds {bounds}.")
    elif any(
        value > math.ceil(actual) if i < 2 else value < math.floor(actual)
        for i, (value, actual) in enumerate(zip(declared, bounds, strict=True))
    ):
        issues.append("CFF head bounds do not enclose the default outlines.")
    return issues


def validate_font(font: TTFont, requested: set[int] | None = None) -> dict:
    _check_structure(font)
    info = describe_font(font)
    bounds = _outline_bounds(font)
    issues = _measure(font, bounds)
    return {
        "checks": {
            "structure": {"status": "pass"},
            "metrics": {
                "status": "fail" if issues else "pass",
                "issues": issues,
                "calculated_bounds": dict(zip(BOX_FIELDS, bounds, strict=True)) if bounds else None,
            },
            "coverage": coverage_report(mapped_unicodes(font), requested),
            "device": {"status": "not_checked"},
        },
        "font": info,
    }
