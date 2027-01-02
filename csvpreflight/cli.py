"""Standalone command-line interface and shared Django command options."""
import argparse
import io
import re
import sys
from importlib import metadata
from pathlib import Path

from .core import validate
from .output import format_result


class ColumnGroup(argparse.Action):
    """Append a group of two or more columns to the list."""

    def __call__(self, parser, namespace, columns, option_string=None):
        if len(columns) < 2 or len(set(columns)) < len(columns):
            raise argparse.ArgumentError(self, "expected two or more different columns")
        setattr(namespace, self.dest, [*getattr(namespace, self.dest), columns])


def compile_pattern(column, regex):
    """Return the column with its compiled pattern, or raise a ValueError that names the column."""
    try:
        return column, re.compile(regex)
    except (re.error, OverflowError) as exc:  # a{99999999999} is an OverflowError.
        raise ValueError(f"invalid pattern for {column}: {exc}") from exc


class ColumnPattern(argparse.Action):
    """Append a column and its pattern to the list. A broken pattern stops here, before the file is opened."""

    def __call__(self, parser, namespace, values, option_string=None):
        try:
            pattern = compile_pattern(*values)
        except ValueError as exc:
            raise argparse.ArgumentError(self, str(exc)) from exc
        setattr(namespace, self.dest, [*getattr(namespace, self.dest), pattern])


def add_arguments(parser):
    parser.add_argument("path", type=Path, help="UTF-8 CSV to check, or - for standard input")
    parser.add_argument("--required", action="append", default=[], metavar="COLUMN")
    parser.add_argument("--unique", action="append", default=[], metavar="COLUMN")
    parser.add_argument("path", type=Path, help="UTF-8 CSV to check")
    parser.add_argument("--required", action="append", default=[], metavar="COLUMN",
                        help="Report blank values in this column. Repeat for more columns.")
    parser.add_argument("--unique", action="append", default=[], metavar="COLUMN",
                        help="Report duplicate values in this column. Repeat for more columns.")
    parser.add_argument("--unique-together", nargs="+", action=ColumnGroup, default=[], metavar="COLUMN",
                        help="Report rows that repeat the values of two or more columns. Put the path first.")
    parser.add_argument("--pattern", nargs=2, action=ColumnPattern, default=[], metavar=("COLUMN", "REGEX"),
                        help="Report values in this column that do not fully match the pattern.")
    parser.add_argument("--format", choices=("text", "json"), default="text")


def check(path, **rules):
    if str(path) == "-":
        stream = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8-sig", newline="")
        try:
            return validate(stream, **rules)
        finally:
            stream.detach()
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
        issues = check(args.path, required=args.required, unique=args.unique, unique_together=args.unique_together,
                       patterns=args.pattern)
    except (OSError, UnicodeError) as exc:
        print(f"Could not read CSV: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(format_result(issues, args.format))
        return int(bool(issues))
    for issue in issues:
        print(issue, file=sys.stderr)
    if not issues:
        print("CSV passed.")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
