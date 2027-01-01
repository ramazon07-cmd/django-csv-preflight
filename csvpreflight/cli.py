"""Standalone command-line interface and shared Django command options."""
import argparse
import sys
from functools import partial
from importlib import metadata
from pathlib import Path

from .core import validate


def positive_int(text):
    try:
        number = int(text)
    except ValueError:
        number = 0
    if number < 1:
        raise argparse.ArgumentTypeError(f"must be a whole number of 1 or more, not {text!r}")
    return number


def add_arguments(parser):
    parser.add_argument("path", type=Path, help="UTF-8 CSV to check")
    parser.add_argument("--required", action="append", default=[], metavar="COLUMN")
    parser.add_argument("--unique", action="append", default=[], metavar="COLUMN")
    parser.add_argument("--max-issues", type=positive_int, metavar="N",
                        help="Print only the first N issues and count the rest")


def check(path, **rules):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return validate(stream, **rules)


def print_issues(issues, write, limit=None):
    """Pass each line to ``write``. Without a ``limit``, print every issue."""
    shown = issues[:limit]
    for issue in shown:
        write(str(issue))
    if len(issues) > len(shown):
        write(f"{len(issues) - len(shown)} more issue(s) not shown.")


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
        issues = check(args.path, required=args.required, unique=args.unique)
    except (OSError, UnicodeError) as exc:
        print(f"Could not read CSV: {exc}", file=sys.stderr)
        return 2
    print_issues(issues, partial(print, file=sys.stderr), args.max_issues)
    if not issues:
        print("CSV passed.")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
