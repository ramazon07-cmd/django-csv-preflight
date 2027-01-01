"""Standalone command-line interface and shared Django command options."""
import argparse
import io
import sys
from importlib import metadata
from pathlib import Path

from .core import validate


class UnknownEncodingError(ValueError):
    """The requested codec is unavailable or cannot decode text."""


def add_arguments(parser):
    parser.add_argument("path", type=Path, help="CSV to check")
    parser.add_argument(
        "--encoding",
        default="utf-8-sig",
        metavar="NAME",
        help="File encoding (default: utf-8-sig)",
    )
    parser.add_argument(
        "--required",
        action="append",
        default=[],
        metavar="COLUMN",
        help="Report blank values in this column. Repeat for more columns.",
    )
    parser.add_argument(
        "--unique",
        action="append",
        default=[],
        metavar="COLUMN",
        help="Report duplicate values in this column. Repeat for more columns.",
    )


def check(path, *, encoding="utf-8-sig", **rules):
    # Validate the codec separately so unrelated LookupErrors from validation propagate.
    try:
        with io.TextIOWrapper(io.BytesIO(), encoding=encoding):
            pass
    except LookupError as exc:
        raise UnknownEncodingError(f"Unknown or unsupported text encoding: {encoding}") from exc
    with path.open(encoding=encoding, newline="") as stream:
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
        issues = check(args.path, encoding=args.encoding, required=args.required, unique=args.unique)
    except (OSError, UnicodeError, UnknownEncodingError) as exc:
        print(f"Could not read CSV: {exc}", file=sys.stderr)
        return 2
    for issue in issues:
        print(issue, file=sys.stderr)
    if not issues:
        print("CSV passed.")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
