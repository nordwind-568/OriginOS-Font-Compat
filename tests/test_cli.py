import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

from originos_font_compat.coverage import parse_unicodes, unicode_ranges
from originos_font_compat.output import staged_output
from originos_font_compat.processing import parse_axes
from originos_font_compat.reports import compare_fonts, describe_font


def run_cli(*arguments):
    return subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "originos_font_compat",
            "--json",
            *map(str, arguments),
        ],
        check=False,
        capture_output=True,
        encoding="utf-8",
    )


def read_report(*arguments, code=0):
    result = run_cli(*arguments)
    assert result.returncode == code, result.stderr + result.stdout
    return json.loads(result.stdout)


def test_inspect_reports_metadata_and_metrics(make_test_font):
    data = read_report("inspect", make_test_font(variable=True))
    assert data["family"] == "Synthetic Compat"
    assert data["version"] == "Version 1.000"
    assert data["outline"] == "glyf"
    assert data["glyph_count"] == 9
    assert data["unicode_count"] == 7
    assert data["table_presence"] == {
        "glyf": True,
        "fvar": True,
        "GPOS": True,
        "GSUB": True,
        "GDEF": True,
    }
    assert data["axes"]["wght"] == {"name": "Weight", "min": 100.0, "default": 400.0, "max": 900.0}
    assert data["metrics"]["hhea.lineGap"] == 15
    assert data["metrics_em"]["OS/2.sTypoLineGap"] == 0.025


def test_static_adapt_unicode_space_path_and_normalized_comparison(make_test_font, tmp_path):
    source = make_test_font("原始 字体.ttf")
    before = source.read_bytes()
    directory = tmp_path / "输出 目录"
    data = read_report("adapt", source, "--output-dir", directory)
    assert Path(data["output"]) == directory / "原始 字体.adapt.ttf"
    assert data["checks"]["structure"]["status"] == "pass"
    assert data["checks"]["metrics"]["status"] == "pass"
    assert data["checks"]["coverage"]["status"] == "not_checked"
    assert data["checks"]["device"]["status"] == "not_checked"
    assert data["removed_unicode_count"] == 0
    assert data["changes"]["metrics_delta_em"]["head.yMax"] == 0
    assert data["after"]["unicode_count"] == 7
    assert source.read_bytes() == before


def test_variable_font_pins_all_axes(make_test_font):
    source = make_test_font(variable=True)
    data = read_report("instance", source, "--axis", "wght=900", "--axis", "opsz=18")
    assert data["axis_location"] == {"wght": 900, "opsz": 18, "wdth": 100}
    assert data["after"]["variable"] is False
    assert data["after"]["weight_class"] == 900
    with TTFont(data["output"]) as font:
        assert "gvar" not in font
        assert font["glyf"]["A"].yMax == 900
        assert font["glyf"]["composite"].yMax == 1100


@pytest.mark.parametrize(
    "assignment, response", [("MISS=1", "Unknown axes"), ("wght=99", "outside")]
)
def test_font_specific_axis_errors(make_test_font, assignment, response):
    data = read_report("instance", make_test_font(variable=True), "--axis", assignment, code=1)
    assert response in data["error"]


@pytest.mark.parametrize(
    "options", [["weight=12"], ["wght=nan"], ["wght=inf"], ["wght=400", "wght=500"]]
)
def test_axis_argument_errors(options):
    with pytest.raises(ValueError):
        parse_axes(options)


def test_axis_assignment_accepts_space_padded_opentype_tags():
    assert parse_axes(["AB  =3"]) == {"AB  ": 3.0}


def test_static_font_rejects_axis_instead_of_ignoring_it(make_test_font):
    data = read_report("adapt", make_test_font(), "--axis", "wght=700", code=1)
    assert "is static" in data["error"]


def test_cff_conversion_uses_quadratic_outlines_and_keeps_vertical_origin(make_test_font, tmp_path):
    source = make_test_font("curves.otf", cff=True, vertical=True)
    destination = tmp_path / "converted.ttf"
    data = read_report("convert", source, "-o", destination)
    assert data["before"]["outline"] == "CFF"
    assert data["after"]["outline"] == "glyf"
    assert data["after"]["table_presence"]["GSUB"]
    assert data["after"]["table_presence"]["GPOS"]
    with TTFont(destination) as font:
        assert font.sfntVersion == "\x00\x01\x00\x00"
        assert "CFF " not in font
        assert "loca" in font
        assert "VORG" not in font
        glyph = font["glyf"]["A"]
        assert any(not (flag & 1) for flag in glyph.flags)
        assert glyph.yMax + font["vmtx"].metrics["A"][1] == 850
    assert "CFF hinting" in data["warnings"][0]


def test_cff2_adapt_instances_before_conversion(make_test_font):
    source = make_test_font("variable.otf", cff2=True)
    data = read_report("adapt", source, "--axis", "wght=900", "--unicodes", "U+0041")
    assert data["before"]["outline"] == "CFF2"
    assert data["after"]["outline"] == "glyf"
    assert not data["after"]["variable"]
    assert data["after"]["metrics"]["head.yMax"] == 800


def test_subset_recalculates_bounds_and_closes_layout(make_test_font):
    source = make_test_font()
    data = read_report("subset", source, "--unicodes", "U+0041-0042,U+00C1,U+0301")
    assert data["before"]["metrics"]["head.yMax"] == 2000
    assert data["after"]["metrics"]["head.yMax"] == 800
    assert data["changes"]["metrics_delta_em"]["head.height"] == pytest.approx(-1.2)
    assert data["removed_unicode_count"] == 3
    assert data["checks"]["coverage"]["status"] == "pass"
    assert all(data["after"]["table_presence"][tag] for tag in ("GSUB", "GPOS", "GDEF"))
    with TTFont(data["output"]) as font:
        assert set(font.getBestCmap()) == {65, 66, 193, 769}
        assert "AB" in font.getGlyphOrder()
        assert "han" not in font.getGlyphOrder()


def test_subset_keeps_variation_sequences_for_selected_base(make_test_font):
    data = read_report("subset", make_test_font(uvs=True), "--unicodes", "U+0041")
    with TTFont(data["output"]) as font:
        [mapping] = [t.uvsDict for t in font["cmap"].tables if t.format == 14]
        assert mapping == {0xFE0F: [(65, "AB")]}


def test_subset_presets_are_opt_in_and_report_missing_codepoints(make_test_font):
    data = read_report("adapt", make_test_font(), "--preset", "latin")
    assert data["removed_unicode_ranges"] == ["U+0301", "U+4E00", "U+1F642"]
    assert data["checks"]["coverage"]["status"] == "fail"
    assert any("fallback font" in warning for warning in data["warnings"])
    assert data["checks"]["structure"]["status"] == "pass"


def test_cff_subset_preserves_otf_format(make_test_font):
    data = read_report("subset", make_test_font("static.otf", cff=True), "--unicodes", "U+0041")
    assert data["after"]["outline"] == "CFF"
    assert Path(data["output"]).suffix == ".otf"


def test_validate_distinguishes_structure_metrics_coverage_and_device(make_test_font):
    source = make_test_font(stale_bounds=True)
    report = read_report("validate", source, "--unicodes", "U+0041,U+4E01", code=1)
    assert {name: check["status"] for name, check in report["checks"].items()} == {
        "structure": "pass",
        "metrics": "fail",
        "coverage": "fail",
        "device": "not_checked",
    }
    report = read_report("adapt", source)
    assert report["after"]["metrics"]["head.yMax"] == 2000
    assert report["checks"]["metrics"]["status"] == "pass"


def test_validate_rejects_invalid_and_truncated_fonts(make_test_font, tmp_path):
    bad = tmp_path / "bad.ttf"
    bad.write_bytes(b"bad font")
    cut = tmp_path / "truncated.ttf"
    cut.write_bytes(make_test_font().read_bytes()[:250])
    for candidate in (bad, cut):
        report = read_report("validate", candidate, code=1)
        assert report["checks"]["structure"]["status"] == "fail"
        assert report["checks"]["metrics"]["status"] == "not_checked"


def test_normalization_between_different_upm_fonts(make_test_font):
    with (
        TTFont(make_test_font("1000.ttf")) as first,
        TTFont(make_test_font("2000.ttf", scale=2)) as second,
    ):
        report = compare_fonts(describe_font(first), describe_font(second))
    assert report["metrics_delta_em"]["head.height"] == 0
    assert report["metrics_delta_em"]["hhea.ascent"] == 0


@pytest.mark.parametrize("selection", ["", "coffee", "U+0100-00FF", "U+D7FF-E000", "U+110000"])
def test_unicode_parser_rejects_invalid_selections(selection):
    with pytest.raises(ValueError):
        parse_unicodes(selection)


def test_unicode_parser_accepts_mixed_ascii_and_supplementary_ranges():
    points = parse_unicodes("U+0041-U+0043, 0042 u+1f642")
    assert unicode_ranges(points) == ["U+0041-0043", "U+1F642"]


def test_subset_without_any_matching_codepoints_writes_nothing(make_test_font, tmp_path):
    source = make_test_font()
    output = tmp_path / "output.ttf"
    data = read_report("subset", source, "--unicodes", "U+2603", "-o", output, code=1)
    assert "None of the requested" in data["error"]
    assert not output.exists()
    assert not list(tmp_path.glob("*.tmp"))


def test_batch_continues_and_skips_temporary_outputs(make_test_font, tmp_path):
    (tmp_path / "0 broken.ttf").write_bytes(b"bad")
    (tmp_path / "ignored.ttf.tmp").write_bytes(b"bad")
    make_test_font("1 字体.ttf")
    make_test_font("2 cubic.otf", cff=True)
    directory = tmp_path / "Batch Output"
    data = read_report("batch", tmp_path, "--output-dir", directory, "--suffix=-compat", code=1)
    assert (data["total"], data["succeeded"], data["failed"]) == (3, 2, 1)
    assert {path.name for path in directory.iterdir()} == {
        "1 字体-compat.ttf",
        "2 cubic-compat.ttf",
    }


def test_batch_detects_ambiguous_names_even_with_overwrite(make_test_font, tmp_path):
    make_test_font("both.ttf")
    make_test_font("both.otf", cff=True)
    make_test_font("unique.ttf")
    data = read_report("batch", tmp_path, "--overwrite", code=1)
    assert (data["succeeded"], data["failed"]) == (1, 2)
    assert {item.name for item in (tmp_path / "originos-output").iterdir()} == {"unique.adapt.ttf"}


def test_batch_will_not_replace_another_input_font(make_test_font, tmp_path):
    make_test_font("one.ttf")
    other = make_test_font("one-copy.ttf")
    original = other.read_bytes()
    data = read_report(
        "batch", tmp_path, "--output-dir", tmp_path, "--suffix=-copy", "--overwrite", code=1
    )
    assert (data["succeeded"], data["failed"]) == (1, 1)
    assert other.read_bytes() == original


def test_output_collision_explicit_overwrite_and_source_protection(make_test_font, tmp_path):
    source = make_test_font()
    before = source.read_bytes()
    outgoing = tmp_path / "output.ttf"
    outgoing.write_bytes(b"keep this")
    assert "Output exists" in read_report("adapt", source, "-o", outgoing, code=1)["error"]
    assert outgoing.read_bytes() == b"keep this"
    read_report("adapt", source, "-o", outgoing, "--overwrite")
    assert outgoing.read_bytes() == before
    data = read_report("adapt", source, "-o", source, "--overwrite", code=1)
    assert "replace a source" in data["error"]
    assert source.read_bytes() == before


def test_output_hard_link_is_protected(make_test_font, tmp_path):
    source = make_test_font()
    outgoing = tmp_path / "same-file.ttf"
    try:
        os.link(source, outgoing)
    except OSError as exc:
        pytest.skip(f"Filesystem does not support hard links: {exc}")
    data = read_report("adapt", source, "-o", outgoing, "--overwrite", code=1)
    assert "hard link" in data["error"]


@pytest.mark.skipif(os.name != "nt", reason="NTFS stream syntax is Windows-specific")
def test_output_rejects_windows_alternate_data_stream(make_test_font, tmp_path):
    source = make_test_font()
    destination = tmp_path / "sample.ttf:derived.ttf"
    data = read_report("adapt", source, "-o", destination, "--overwrite", code=1)
    assert "regular Windows filename" in data["error"]
    assert not destination.exists()


def test_output_race_does_not_clobber_new_file(tmp_path):
    destination = tmp_path / "final.ttf"
    with pytest.raises(FileExistsError), staged_output(destination, (), overwrite=False) as staged:
        staged.write_bytes(b"processed")
        destination.write_bytes(b"concurrent")
    assert destination.read_bytes() == b"concurrent"
    assert not staged.exists()


def test_failed_verification_cleans_temp_and_keeps_previous_output(make_test_font, tmp_path):
    source = make_test_font()
    with TTFont(source) as font:
        font["hhea"].descent = 10
        font.save(source)
    output = tmp_path / "existing.ttf"
    output.write_bytes(b"previous")
    data = read_report("adapt", source, "-o", output, "--overwrite", code=1)
    assert "descent signs" in data["error"]
    assert output.read_bytes() == b"previous"
    assert not list(tmp_path.glob("*.tmp"))
