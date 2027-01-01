"""Standalone command-line interface and shared Django command options."""
import argparse
import sys
from importlib import metadata
from pathlib import Path

from .core import validate


def add_arguments(parser):
    parser.add_argument("path", type=Path, help="UTF-8 CSV to check")
    parser.add_argument("--required", action="append", default=[], metavar="COLUMN",
                        help="Report blank values in this column. Repeat for more columns.")
    parser.add_argument("--unique", action="append", default=[], metavar="COLUMN",
                        help="Report duplicate values in this column. Repeat for more columns.")
    parser.add_argument("--ignore-case", action="store_true",
                        help="Compare unique values without regard to letter case.")


def check(path, **rules):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return validate(stream, **rules)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a CSV without importing it.")
    try:
        version = metadata.version("django-csv-preflight")
    except metadata.PackageNotFoundError:
        version = "unknown"
    parser.add_argument("--version", action="version", version=version)
    add_arguments(parser)
    args = parser.parse_args(argv)
    try:
        issues = check(args.path, required=args.required, unique=args.unique, ignore_case=args.ignore_case)
    except (OSError, UnicodeError) as exc:
        print(f"Could not read CSV: {exc}", file=sys.stderr)
        return 2
    for issue in issues:
        print(issue, file=sys.stderr)
    if not issues:
        print("CSV passed.")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
