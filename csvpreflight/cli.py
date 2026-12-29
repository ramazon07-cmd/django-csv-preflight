"""Standalone command-line interface and shared Django command options."""
import argparse
import sys
from importlib import metadata
from pathlib import Path

from .core import validate


class InvalidDelimiter(ValueError):
    """The delimiter option is not a supported separator."""


def add_arguments(parser):
    parser.add_argument("path", type=Path, help="UTF-8 CSV to check")
    parser.add_argument("--required", action="append", default=[], metavar="COLUMN")
    parser.add_argument("--unique", action="append", default=[], metavar="COLUMN")
    parser.add_argument("--delimiter", default=",", help="Field separator: one character or tab (default: comma)")


def check(path, *, delimiter=",", **rules):
    if delimiter == "tab":
        delimiter = "\t"
    if not isinstance(delimiter, str) or len(delimiter) != 1 or delimiter in ('"', "\n", "\r"):
        raise InvalidDelimiter("Delimiter must be one character or the word tab.")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return validate(stream, delimiter=delimiter, **rules)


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
        issues = check(args.path, required=args.required, unique=args.unique, delimiter=args.delimiter)
    except InvalidDelimiter as exc:
        print(exc, file=sys.stderr)
        return 2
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
