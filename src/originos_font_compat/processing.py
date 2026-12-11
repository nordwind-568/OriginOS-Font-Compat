"""Font transformations and verified output generation."""

import logging
import math
import re
from collections.abc import Sequence
from pathlib import Path

from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.roundTools import otRound
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.varLib.instancer import instantiateVariableFont

from .coverage import unicode_ranges
from .output import staged_output
from .reports import (
    compare_fonts,
    describe_font,
    font_axes,
    mapped_unicodes,
    open_font,
    outline_table,
    validate_font,
)

LOG = logging.getLogger(__name__)
AXIS_TAG = re.compile(r"[A-Za-z][A-Za-z0-9 ]{3}")


def parse_axes(arguments: Sequence[str]) -> dict[str, float]:
    axes = {}
    for argument in arguments:
        tag, separator, raw = argument.partition("=")
        if not separator or not AXIS_TAG.fullmatch(tag) or not raw:
            raise ValueError(
                f"Invalid axis assignment: {argument!r}. Use TAG=VALUE, e.g. wght=600."
            )
        if tag in axes:
            raise ValueError(f"Axis {tag!r} was supplied more than once.")
        try:
            value = float(raw)
        except ValueError as exc:
            raise ValueError(f"Invalid value for axis {tag!r}: {raw!r}.") from exc
        if not math.isfinite(value):
            raise ValueError(f"Axis {tag!r} requires a finite value.")
        axes[tag] = value
    return axes


def _instantiate(font: TTFont, axes: dict[str, float]) -> dict[str, float]:
    available = font_axes(font)
    if not available:
        raise ValueError("The input font is static and does not accept axis values.")
    unknown = axes.keys() - available.keys()
    if unknown:
        raise ValueError(
            f"Unknown axes: {', '.join(sorted(unknown))}. Available: {', '.join(available)}."
        )
    location = {}
    for tag, axis in available.items():
        value = axes.get(tag, axis["default"])
        if not axis["min"] <= value <= axis["max"]:
            raise ValueError(f"Axis {tag}={value:g} is outside [{axis['min']:g}, {axis['max']:g}].")
        location[tag] = value
    LOG.info("Instancing at %s", " ".join(f"{tag}={value:g}" for tag, value in location.items()))
    instantiateVariableFont(font, location, inplace=True, downgradeCFF2="CFF2" in font)
    if "fvar" in font:
        raise ValueError("FontTools did not produce a static instance.")
    return location


def _convert_cff(font: TTFont) -> None:
    flavor = outline_table(font)
    if flavor == "glyf":
        raise ValueError("The input already has TrueType outlines. Use adapt to process it.")
    if "fvar" in font:
        raise ValueError("Convert requires static outlines. Use adapt to instance and convert.")
    unsupported = set(font.keys()) & {
        "EBDT",
        "EBLC",
        "CBDT",
        "CBLC",
        "bdat",
        "bloc",
        "sbix",
        "VARC",
    }
    if unsupported:
        raise ValueError(
            f"CFF conversion does not support these tables: {', '.join(sorted(unsupported))}."
        )
    if "VORG" in font and "vmtx" not in font:
        raise ValueError("Cannot translate CFF vertical origins without vmtx.")

    LOG.info("Converting %s cubic outlines to TrueType quadratics", flavor.strip())
    glyph_set = font.getGlyphSet()
    converted = {}
    vertical_offsets = {}
    vertical = font.get("vmtx")
    origin = font.get("VORG")
    # Use a UPM-relative approximation tolerance. TT coordinates are rounded to integers.
    tolerance = font["head"].unitsPerEm / 2048
    for name, outline in glyph_set.items():
        drawing = DecomposingRecordingPen(glyph_set)
        outline.draw(drawing)
        target = TTGlyphPen(None)
        drawing.replay(Cu2QuPen(target, tolerance, reverse_direction=True))
        converted[name] = target.glyph()
        if vertical is not None:
            if origin is not None:
                vertical_offsets[name] = origin[name]
            else:
                pen = BoundsPen(glyph_set)
                drawing.replay(pen)
                y_max = otRound(pen.bounds[3]) if pen.bounds else 0
                vertical_offsets[name] = y_max + vertical.metrics[name][1]

    font.setGlyphOrder(list(converted))
    font["glyf"] = newTable("glyf")
    builder = FontBuilder(font=font)
    builder.setupGlyf(converted)
    builder.setupMaxp()
    for name, glyph in converted.items():
        if glyph.numberOfContours:
            advance, _ = font["hmtx"].metrics[name]
            font["hmtx"].metrics[name] = (advance, glyph.xMin)
        if vertical is not None:
            advance, _ = vertical.metrics[name]
            top_bearing = vertical_offsets[name] - getattr(glyph, "yMax", 0)
            vertical.metrics[name] = (advance, top_bearing)
    if origin is not None:
        del font["VORG"]
    del font[flavor]
    font.sfntVersion = "\x00\x01\x00\x00"


def _subset(font: TTFont, selected: set[int], original: set[int]) -> None:
    if not selected & original:
        raise ValueError("None of the requested Unicode codepoints map to glyphs in the font.")
    LOG.info("Subsetting Unicode mappings and closing over layout and composite dependencies")
    options = subset.Options()
    options.layout_features = ["*"]
    options.layout_scripts = ["*"]
    options.recalc_bounds = True
    options.glyph_names = True
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.name_legacy = True
    options.notdef_outline = True
    options.retain_all_variation_sequences = True
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=selected)
    subsetter.subset(font)


def process_font(
    mode: str,
    source: Path,
    *,
    output: Path | None = None,
    output_dir: Path | None = None,
    axes: dict[str, float] | None = None,
    selected: set[int] | None = None,
    overwrite: bool = False,
    protected: Sequence[Path] | None = None,
) -> dict:
    with open_font(source) as font:
        before = describe_font(font)
        original = mapped_unicodes(font)
        location = {}
        if any(tag in font for tag in ("VARC", "GLYF")):
            raise ValueError("Processing VARC and extended GLYF outlines is unsupported.")
        if mode == "instance" or mode == "adapt" and (before["variable"] or axes):
            location = _instantiate(font, axes or {})
        if selected is not None:
            _subset(font, selected, original)
        converted = mode == "convert" or mode == "adapt" and before["outline"] != "glyf"
        if converted:
            _convert_cff(font)

        extension = ".ttf" if "glyf" in font else ".otf"
        destination = output
        if destination is None:
            directory = output_dir if output_dir is not None else source.parent
            destination = directory / f"{source.stem}.{mode}{extension}"
        if destination.suffix.lower() != extension:
            raise ValueError(f"Output must use the {extension} extension for these outlines.")
        if "DSIG" in font:
            del font["DSIG"]
        # Loaded outline tables must be compiled for FontTools to recompute their bounds.
        font.ensureDecompiled()
        font.recalcBBoxes = True
        LOG.info("Writing and validating %s", destination)
        with staged_output(destination, protected or (source,), overwrite) as staged:
            font.save(staged)
            # Validation reads the bytes on disk, including the serialized outline bounds.
            with TTFont(staged, lazy=True, checkChecksums=2) as written:
                validation = validate_font(written, selected)
                final = mapped_unicodes(written)
            if validation["checks"]["metrics"]["status"] == "fail":
                raise ValueError("; ".join(validation["checks"]["metrics"]["issues"]))
            expected = original if selected is None else original & selected
            if expected - final or (selected is not None and final - selected):
                raise ValueError("Output cmap does not match the expected Unicode mappings.")

    warnings = []
    removed = original - final
    if selected is not None:
        warnings.append(
            f"Subsetting removed {len(removed)} Unicode mappings. "
            "Excluded characters may be missing or use a fallback font."
        )
        missing = selected - final
        if missing:
            warnings.append(
                f"{len(missing)} requested Unicode codepoints are absent from the output."
            )
    if converted:
        warnings.append("CFF curves were approximated; original CFF hinting was not retained.")
    for warning in warnings:
        LOG.warning("%s", warning)

    after = validation["font"]
    return {
        "source": str(source),
        "output": str(destination),
        "status": "ok",
        "before": before,
        "after": after,
        "changes": compare_fonts(before, after),
        "checks": validation["checks"],
        "axis_location": location,
        "removed_unicode_count": len(removed),
        "removed_unicode_ranges": unicode_ranges(removed),
        "warnings": warnings,
    }
