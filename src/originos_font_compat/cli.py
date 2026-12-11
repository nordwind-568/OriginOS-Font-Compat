"""Command-line interface for OriginOS Font Compat."""

import argparse
import json
import logging
import re
import sys
from collections import Counter
from pathlib import Path

from . import __version__
from .coverage import PRESETS, parse_unicodes
from .processing import parse_axes, process_font
from .reports import FONT_SUFFIXES, describe_font, open_font, validate_font

LOG = logging.getLogger(__name__)


def _report_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="write JSON to stdout"
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", default=argparse.SUPPRESS, help="enable debug logs"
    )


def _unicode_flags(parser: argparse.ArgumentParser, required: bool = False) -> None:
    group = parser.add_mutually_exclusive_group(required=required)
    group.add_argument("--preset", choices=PRESETS, help="named Unicode selection")
    group.add_argument("--unicodes", metavar="RANGES", help="e.g. U+0020-007E,U+4E00-9FFF")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Inspect and prepare fonts for OriginOS.")
    parser.add_argument("--version", action="version", version=__version__)
    _report_flags(parser)
    commands = parser.add_subparsers(dest="command", required=True)
    descriptions = {
        "inspect": "show font tables, axes, coverage counts, and metrics",
        "convert": "convert static CFF outlines to TrueType",
        "instance": "pin all axes of a variable font to a static location",
        "subset": "subset Unicode ranges and preserve applicable layout rules",
        "adapt": "instance and convert as needed, optionally subset, then verify",
        "batch": "adapt the .ttf and .otf files directly inside a directory",
        "validate": "check font structure, metrics, and optional Unicode coverage",
    }
    for name, description in descriptions.items():
        command = commands.add_parser(name, help=description, description=description)
        _report_flags(command)
        command.add_argument(
            "source", type=Path, metavar="DIRECTORY" if name == "batch" else "FONT"
        )
        if name in {"subset", "adapt", "batch", "validate"}:
            _unicode_flags(command, required=name == "subset")
        if name in {"instance", "adapt", "batch"}:
            command.add_argument(
                "--axis",
                action="append",
                default=[],
                metavar="TAG=VALUE",
                help="pin one axis, e.g. wght=600 (repeatable; other axes use their defaults)",
            )
        if name in {"convert", "instance", "subset", "adapt", "batch"}:
            outputs = command.add_mutually_exclusive_group()
            if name == "batch":
                command.add_argument(
                    "--suffix", default=".adapt", help="append to each output stem"
                )
            else:
                outputs.add_argument("-o", "--output", type=Path, help="output file name or path")
            outputs.add_argument("--output-dir", type=Path, help="directory for generated fonts")
            command.add_argument(
                "--overwrite", action="store_true", help="replace existing outputs"
            )
    return parser


def _show_inspection(info: dict) -> None:
    name = (
        info["full_name"] or " ".join(filter(None, (info["family"], info["style"]))) or "(unnamed)"
    )
    print(f"{name} | {info['version'] or info['font_revision']}")
    print(
        f"{info['outline']} | {'variable' if info['variable'] else 'static'} | UPM {info['units_per_em']}"
    )
    print(f"Weight {info['weight_class']} | width {info['width_class']}")
    print(f"{info['unicode_count']} Unicode mappings | {info['glyph_count']} glyphs")
    print("Tables: " + ", ".join(info["tables"]))
    for tag, axis in info["axes"].items():
        print(
            f"  {tag} {axis['name'] or ''}: {axis['min']:g}–{axis['max']:g}; default {axis['default']:g}"
        )
    for metric, value in info["metrics"].items():
        normalized = info["metrics_em"].get(metric)
        print(
            f"  {metric}: {value}" + (f" ({normalized:.4f} em)" if normalized is not None else "")
        )


def _show_checks(checks: dict) -> None:
    print("Checks: " + ", ".join(f"{name}={check['status']}" for name, check in checks.items()))
    for issue in checks["metrics"].get("issues", []):
        print(f"  {issue}")
    coverage = checks["coverage"]
    if coverage.get("missing_count"):
        ranges = coverage["missing_ranges"]
        preview = ", ".join(ranges[:8]) + (", …" if len(ranges) > 8 else "")
        print(f"  Missing requested codepoints ({coverage['missing_count']}): {preview}")


def _show_result(result: dict) -> None:
    before, after = result["before"], result["after"]
    print(f"{result['source']} → {result['output']}")
    print(f"  Glyphs: {before['glyph_count']} → {after['glyph_count']}")
    print(f"  Mapped codepoints: {before['unicode_count']} → {after['unicode_count']}")
    for metric in ("head.yMin", "head.yMax", "head.height"):
        original, final = before["metrics_em"].get(metric), after["metrics_em"].get(metric)
        if original is not None and final is not None:
            print(f"  {metric}: {original:.4f} → {final:.4f} em")
    _show_checks(result["checks"])


def _failure(source: Path, exc: Exception) -> dict:
    LOG.error("%s: %s", source, str(exc) or type(exc).__name__)
    LOG.debug("Processing error", exc_info=exc)
    return {"source": str(source), "status": "error", "error": str(exc) or type(exc).__name__}


def _batch(args: argparse.Namespace, axes: dict, selected: set[int] | None) -> dict:
    if re.search(r'[<>:"/\\|?*\x00-\x1F]', args.suffix):
        raise ValueError("--suffix must be a filename fragment without path separators.")
    sources = sorted(
        (
            item
            for item in args.source.iterdir()
            if item.is_file() and item.suffix.lower() in FONT_SUFFIXES
        ),
        key=lambda item: (item.name.casefold(), item.name),
    )
    if not sources:
        raise ValueError("No .ttf or .otf files found in the input directory.")
    directory = args.output_dir or args.source / "originos-output"
    destinations = [directory / f"{source.stem}{args.suffix}.ttf" for source in sources]
    # Detect the same output name on case-insensitive filesystems before writing anything.
    keys = [destination.name.casefold() for destination in destinations]
    counts = Counter(keys)
    results = []
    for number, (source, destination, key) in enumerate(
        zip(sources, destinations, keys, strict=True), start=1
    ):
        LOG.info("[%d/%d] %s", number, len(sources), source.name)
        try:
            if counts[key] > 1:
                raise ValueError(f"Multiple inputs map to {destination}. Rename the inputs.")
            result = process_font(
                "adapt",
                source,
                output=destination,
                axes=axes,
                selected=selected,
                overwrite=args.overwrite,
                protected=sources,
            )
        except Exception as exc:
            result = _failure(source, exc)
        results.append(result)
    succeeded = sum(result["status"] == "ok" for result in results)
    return {
        "status": "ok" if succeeded == len(results) else "error",
        "total": len(results),
        "succeeded": succeeded,
        "failed": len(results) - succeeded,
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty() and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = build_parser()
    args = parser.parse_args(argv)
    as_json = getattr(args, "json", False)
    verbose = getattr(args, "verbose", False)
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO, format="%(levelname)s: %(message)s"
    )
    logging.getLogger("fontTools").setLevel(logging.DEBUG if verbose else logging.WARNING)

    try:
        ranges = PRESETS.get(getattr(args, "preset", None)) or getattr(args, "unicodes", None)
        selected = parse_unicodes(ranges) if ranges is not None else None
        axes = parse_axes(getattr(args, "axis", []))
    except ValueError as exc:
        parser.error(str(exc))

    status = 0
    try:
        if args.command == "inspect":
            with open_font(args.source) as font:
                result = describe_font(font)
            if not as_json:
                _show_inspection(result)
        elif args.command == "validate":
            with open_font(args.source) as font:
                result = validate_font(font, selected)
            status = int(any(check["status"] == "fail" for check in result["checks"].values()))
            if not as_json:
                _show_inspection(result["font"])
                _show_checks(result["checks"])
        elif args.command == "batch":
            result = _batch(args, axes, selected)
            status = int(bool(result["failed"]))
            if not as_json:
                for item in result["results"]:
                    if item["status"] == "ok":
                        _show_result(item)
                print(
                    f"Batch complete: {result['succeeded']} succeeded, {result['failed']} failed."
                )
        else:
            result = process_font(
                args.command,
                args.source,
                output=args.output,
                output_dir=args.output_dir,
                axes=axes,
                selected=selected,
                overwrite=args.overwrite,
            )
            if not as_json:
                _show_result(result)
    except KeyboardInterrupt:
        LOG.error("Interrupted.")
        return 130
    except Exception as exc:
        result = _failure(args.source, exc)
        status = 1
        if args.command == "validate":
            result["checks"] = {
                "structure": {"status": "fail", "error": result["error"]},
                "metrics": {"status": "not_checked"},
                "coverage": {"status": "not_checked"},
                "device": {"status": "not_checked"},
            }
    if as_json:
        print(json.dumps(result, indent=2, allow_nan=False))
    return status


if __name__ == "__main__":
    sys.exit(main())
