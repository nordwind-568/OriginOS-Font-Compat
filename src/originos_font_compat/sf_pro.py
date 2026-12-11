"""Local SF Pro batch profile and read-only inventory."""

import argparse
import json
import logging
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import file_digest
from pathlib import Path

from .coverage import LATIN_RANGES, parse_unicodes, unicode_ranges
from .processing import process_font
from .reports import font_axes, mapped_unicodes, open_font, validate_font

WEIGHTS = {
    100: "Ultralight",
    200: "Thin",
    300: "Light",
    400: "Regular",
    500: "Medium",
    600: "Semibold",
    700: "Bold",
    800: "Heavy",
    900: "Black",
}
GROUPS = {
    "Text": Path("Text"),
    "Display": Path("Display"),
    "Rounded": Path("Rounded"),
    "Text Italic": Path("Italic/Text"),
    "Display Italic": Path("Italic/Display"),
}
LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Face:
    group: str
    weight: int

    @property
    def stem(self) -> str:
        series, _, italic = self.group.partition(" ")
        return f"SF-Pro-{series}-{WEIGHTS[self.weight]}{italic}"

    @property
    def name(self) -> str:
        return f"{self.stem}-Compat.ttf"

    @property
    def input_name(self) -> str:
        if self.group == "Rounded":
            return f"{self.stem}.otf"
        return "SF-Pro-Italic.ttf" if self.group.endswith("Italic") else "SF-Pro.ttf"


def faces(groups=GROUPS, weights=WEIGHTS) -> list[Face]:
    return [
        Face(group, weight)
        for group in GROUPS
        if group in groups
        for weight in WEIGHTS
        if weight in weights
    ]


def _coordinates(path: Path, face: Face) -> dict[str, float]:
    with open_font(path) as font:
        axes = font_axes(font)
        if face.group == "Rounded":
            if axes or font["OS/2"].usWeightClass != face.weight:
                raise ValueError("Expected a static Rounded input with the indicated weight.")
            return {}
    if not {"wght", "opsz"} <= axes.keys():
        raise ValueError("Expected a variable input with wght and opsz axes.")
    result = {"wght": face.weight, "opsz": 17 if face.group.startswith("Text") else 28}
    if "wdth" in axes:
        result["wdth"] = 100
    return result


def _duplicates(entries: list[dict]) -> dict:
    names = defaultdict(list)
    for entry in entries:
        name = entry["font"]["postscript_name"]
        if name:
            names[name].append(entry["file"])
    return {name: paths for name, paths in sorted(names.items()) if len(paths) > 1}


def inventory(directory: Path, required: set[int]) -> dict:
    if not directory.is_dir():
        raise ValueError(f"Font directory does not exist: {directory}")
    expected = {face.name.casefold(): face for face in faces()}
    seen = Counter()
    entries = []
    errors = []
    for path in sorted(directory.rglob("*")):
        if path.suffix.lower() != ".ttf" or not path.is_file():
            continue
        relative = path.relative_to(directory).as_posix()
        face = expected.get(path.name.casefold())
        if face is None:
            errors.append({"file": relative, "error": "Filename is outside the SF Pro profile."})
            continue
        seen[face.name] += 1
        try:
            with open_font(path) as font:
                report = validate_font(font, required)
                points = mapped_unicodes(font)
                info = report["font"]
                names = bool(info["postscript_name"] and info["family"] and info["style"])
                weight_matches = info["weight_class"] == face.weight
                expected_italic = face.group.endswith("Italic")
                italic = bool(font["OS/2"].fsSelection & 1 or font["head"].macStyle & 2)
                checks = report["checks"]
            with path.open("rb") as stream:
                digest = file_digest(stream, "sha256").hexdigest()
            entries.append(
                {
                    "file": relative,
                    "group": face.group,
                    "category": GROUPS[face.group].as_posix(),
                    "expected_weight": face.weight,
                    "weight_matches": weight_matches,
                    "italic_matches": italic == expected_italic,
                    "names_present": names,
                    "sha256": digest,
                    "font": info,
                    "checks": checks,
                    "unicode_ranges": unicode_ranges(points),
                }
            )
            if (
                not (names and weight_matches and italic == expected_italic)
                or info["variable"]
                or info["outline"] != "glyf"
                or any(check["status"] == "fail" for check in checks.values())
            ):
                errors.append({"file": relative, "error": "One or more inventory checks failed."})
        except Exception as exc:
            errors.append({"file": relative, "error": str(exc) or type(exc).__name__})
    missing = [face.name for face in expected.values() if not seen[face.name]]
    repeated = [name for name, count in seen.items() if count > 1]
    return {
        "status": "error" if errors or missing or repeated else "ok",
        "directory": str(directory),
        "required_unicode_ranges": unicode_ranges(required),
        "counts_by_group": dict(Counter(entry["group"] for entry in entries)),
        "missing_files": missing,
        "repeated_filenames": sorted(repeated),
        "duplicate_postscript_names": _duplicates(entries),
        "errors": errors,
        "fonts": entries,
    }


def adapt(source: Path, output: Path, jobs: list[Face], selected: set[int] | None) -> dict:
    inputs = [source / name for name in sorted({face.input_name for face in jobs})]
    results = []
    for index, face in enumerate(jobs, 1):
        path = source / face.input_name
        destination = output / GROUPS[face.group] / face.name
        LOG.info("[%s/%s] %s", index, len(jobs), face.name)
        try:
            result = process_font(
                "adapt",
                path,
                output=destination,
                axes=_coordinates(path, face),
                selected=selected,
                protected=inputs,
            )
        except Exception as exc:
            LOG.error("%s: %s", face.name, str(exc) or type(exc).__name__)
            result = {
                "status": "error",
                "source": str(path),
                "error": str(exc) or type(exc).__name__,
            }
        results.append({"group": face.group, "weight": face.weight, **result})
    failed = sum(result["status"] == "error" for result in results)
    return {
        "status": "error" if failed else "ok",
        "succeeded": len(results) - failed,
        "failed": failed,
        "results": results,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser(
        "inventory", help="check an existing 45-face set without modifying it"
    )
    audit.add_argument("directory", type=Path)
    audit.add_argument("--require-unicodes", default="U+0020-007E")
    build = commands.add_parser(
        "adapt",
        help="process local source files you have permission to modify and use",
    )
    build.add_argument("source", type=Path)
    build.add_argument("--output-dir", type=Path, required=True)
    build.add_argument("--group", action="append", choices=GROUPS)
    build.add_argument("--weight", action="append", type=int, choices=WEIGHTS)
    selection = build.add_mutually_exclusive_group()
    selection.add_argument("--preset", choices=["latin"])
    selection.add_argument("--unicodes")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logging.getLogger("fontTools").setLevel(logging.WARNING)
    try:
        if args.command == "inventory":
            result = inventory(args.directory, parse_unicodes(args.require_unicodes))
        else:
            ranges = LATIN_RANGES if args.preset else args.unicodes
            selected = parse_unicodes(ranges) if ranges is not None else None
            jobs = faces(args.group or GROUPS, args.weight or WEIGHTS)
            result = adapt(args.source, args.output_dir, jobs, selected)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return int(result["status"] != "ok")


if __name__ == "__main__":
    raise SystemExit(main())
