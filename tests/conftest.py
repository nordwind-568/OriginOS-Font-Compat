from pathlib import Path

import pytest
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.psCharStrings import T2CharString
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import newTable
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable
from fontTools.ttLib.tables.TupleVariation import TupleVariation

ORDER = [".notdef", "space", "A", "B", "AB", "acutecomb", "composite", "han", "symbol"]
CMAP = {
    32: "space",
    65: "A",
    66: "B",
    193: "composite",
    769: "acutecomb",
    19968: "han",
    128578: "symbol",
}


def _draw(pen, top, cubic=False):
    pen.moveTo((0, 0))
    pen.lineTo((400, 0))
    if cubic:
        pen.curveTo((450, top // 2), (300, top), (150, top))
    else:
        pen.lineTo((150, top))
    pen.closePath()


def make_font(
    path: Path,
    *,
    variable=False,
    cff=False,
    cff2=False,
    scale=1,
    stale_bounds=False,
    vertical=False,
    uvs=False,
) -> Path:
    is_ttf = not (cff or cff2)
    fb = FontBuilder(1000 * scale, isTTF=is_ttf)
    fb.setupGlyphOrder(ORDER)
    fb.setupCharacterMap(CMAP)
    fb.setupHorizontalMetrics({name: (500 * scale, 0) for name in ORDER})
    fb.setupHorizontalHeader(ascent=800 * scale, descent=-200 * scale, lineGap=15 * scale)
    fb.setupNameTable(
        {"familyName": "Synthetic Compat", "styleName": "Regular", "version": "Version 1.000"}
    )
    fb.setupOS2(
        sTypoAscender=800 * scale,
        sTypoDescender=-200 * scale,
        sTypoLineGap=25 * scale,
        usWinAscent=800 * scale,
        usWinDescent=200 * scale,
    )
    fb.setupPost()
    top = {name: (2000 if name == "han" else 600) * scale for name in ORDER}
    if is_ttf:
        glyphs = {}
        for name in ORDER:
            pen = TTGlyphPen(glyphs)
            if name == "composite":
                pen.addComponent("A", (1, 0, 0, 1, 0, 200 * scale))
            elif name not in {".notdef", "space"}:
                _draw(pen, top[name])
            glyphs[name] = pen.glyph()
        fb.setupGlyf(glyphs)
    elif cff2:
        charstrings = {name: T2CharString(program=[]) for name in ORDER}
        charstrings["A"] = T2CharString(
            program=[0, 0, "rmoveto", 400, 0, "rlineto", -250, 600, 200, 1, "blend", "rlineto"]
        )
        fb.setupFvar([("wght", 100, 400, 900, "Weight")], [])
        fb.setupCFF2(charstrings, regions=[{"wght": (0, 1, 1)}])
    else:
        charstrings = {}
        for name in ORDER:
            pen = T2CharStringPen(500 * scale, None)
            if name not in {".notdef", "space"}:
                _draw(pen, top[name], cubic=True)
            charstrings[name] = pen.getCharString()
        fb.setupCFF(
            "SyntheticCompat-Regular", {"FullName": "Synthetic Compat Regular"}, charstrings, {}
        )
    addOpenTypeFeaturesFromString(
        fb.font,
        "languagesystem DFLT dflt; "
        "table GDEF { GlyphClassDef [A B], [AB], [acutecomb], ; } GDEF; "
        "feature liga { sub A B by AB; } liga; "
        "feature kern { pos A B -15; } kern;",
    )
    if variable:
        fb.setupFvar(
            [
                ("wght", 100, 400, 900, "Weight"),
                ("wdth", 75, 100, 125, "Width"),
                ("opsz", 8, 14, 72, "Optical size"),
            ],
            [],
        )
        gvar = fb.font["gvar"] = newTable("gvar")
        gvar.variations = {
            "A": [TupleVariation({"wght": (0, 1, 1)}, [(0, 0), (0, 0), (0, 300)] + [(0, 0)] * 4)]
        }
    if vertical:
        fb.setupVerticalHeader(ascent=800, descent=-200)
        fb.setupVerticalMetrics({name: (1000, 100) for name in ORDER})
        vorg = fb.font["VORG"] = newTable("VORG")
        vorg.majorVersion, vorg.minorVersion = 1, 0
        vorg.defaultVertOriginY = 825
        vorg.VOriginRecords = {"A": 850}
    if uvs:
        subtable = CmapSubtable.newSubtable(14)
        subtable.platformID, subtable.platEncID, subtable.language = 0, 5, 0xFF
        subtable.cmap = {}
        subtable.uvsDict = {0xFE0F: [(65, "AB"), (66, None)]}
        fb.font["cmap"].tables.append(subtable)
    if stale_bounds:
        fb.font.recalcBBoxes = False
        fb.font["head"].xMax, fb.font["head"].yMax = 10, 10
    fb.save(path)
    return path


@pytest.fixture
def make_test_font(tmp_path):
    def create(name="sample.ttf", **options):
        return make_font(tmp_path / name, **options)

    return create
