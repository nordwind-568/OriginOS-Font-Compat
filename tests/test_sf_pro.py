from pathlib import Path

from fontTools.ttLib import TTFont

from originos_font_compat.sf_pro import Face, adapt, faces, inventory


def test_profile_models_all_45_faces():
    jobs = faces()
    assert len(jobs) == len({face.name for face in jobs}) == 45
    assert Face("Text Italic", 600).input_name == "SF-Pro-Italic.ttf"
    assert Face("Rounded", 600).input_name == "SF-Pro-Rounded-Semibold.otf"


def test_inventory_reports_duplicate_names_and_missing_profiles(make_test_font, tmp_path):
    first = make_test_font(Face("Text", 400).name)
    second = make_test_font(Face("Display", 400).name)
    for path in (first, second):
        with TTFont(path) as font:
            font["name"].setName("SyntheticCompat-Regular", 6, 3, 1, 0x409)
            font.save(path)
    report = inventory(tmp_path, {65, 19968})
    assert not report["errors"]
    assert len(report["missing_files"]) == 43
    assert set(next(iter(report["duplicate_postscript_names"].values()))) == {
        first.name,
        second.name,
    }
    assert all(item["checks"]["coverage"]["status"] == "pass" for item in report["fonts"])
    assert all("U+4E00" in item["unicode_ranges"] for item in report["fonts"])


def test_inventory_reports_weight_and_coverage_mismatch(make_test_font, tmp_path):
    make_test_font(Face("Text", 600).name)
    result = inventory(tmp_path, {65, 0x2603})
    [font] = result["fonts"]
    assert not font["weight_matches"]
    assert font["checks"]["structure"]["status"] == "pass"
    assert font["checks"]["coverage"]["status"] == "fail"
    assert result["status"] == "error"


def test_profile_pins_axes_converts_rounded_and_continues(make_test_font, tmp_path):
    source = make_test_font("SF-Pro.ttf", variable=True)
    before = source.read_bytes()
    make_test_font("SF-Pro-Rounded-Regular.otf", cff=True)
    output = tmp_path / "Output"
    choices = [
        Face("Text Italic", 600),
        Face("Text", 600),
        Face("Display", 600),
        Face("Rounded", 400),
    ]
    report = adapt(tmp_path, output, choices, {65})
    assert (report["succeeded"], report["failed"]) == (3, 1)
    _, text, display, rounded = report["results"]
    assert text["axis_location"] == {"wght": 600, "opsz": 17, "wdth": 100}
    assert display["axis_location"]["opsz"] == 28
    assert rounded["after"]["outline"] == "glyf"
    for face, result in zip(choices[1:], report["results"][1:], strict=True):
        destination = Path(result["output"])
        assert destination == output / face.group / face.name
        with TTFont(destination) as font:
            assert "fvar" not in font and set(font.getBestCmap()) == {65}
    assert source.read_bytes() == before


def test_italic_profile_uses_nested_output(make_test_font, tmp_path):
    make_test_font("SF-Pro-Italic.ttf", variable=True)
    output = tmp_path / "adapted"
    [result] = adapt(tmp_path, output, [Face("Display Italic", 600)], None)["results"]
    assert result["status"] == "ok"
    assert Path(result["output"]).parent == output / "Italic" / "Display"
