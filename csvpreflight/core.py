"""Read-only CSV validation."""
import csv
import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Issue:
    """A validation issue, with optional metadata excluded from equality and hashing."""

    line: int
    message: str
    code: str | None = field(default=None, compare=False, repr=False)
    column: str | None = field(default=None, compare=False, repr=False)

    def __str__(self):
        return f"Line {self.line}: {self.message}"


def validate(stream, *, required=(), unique=(), unique_together=(), patterns=(), unique_if_present=(), checks=None,
             normalize=None):
    """Return issues with physical start-line numbers. Column names are case-sensitive.

    Columns in ``required`` and ``unique`` must be in the file. ``unique_if_present`` and
    ``checks`` skip columns that are not. ``checks`` maps a column to a function that takes
    a trimmed value, never a blank one, and returns a list of error messages.
    ``unique_together`` is a list of column groups. Their columns must be in the file too.
    The same goes for ``patterns``, a list of (column, regular expression) pairs.
    """
    required = tuple(dict.fromkeys(required))
    unique = tuple(dict.fromkeys(unique))
    # The order of the columns makes no difference, so "a b" and "b a" are one group.
    unique_together = {frozenset(columns): tuple(columns) for columns in unique_together}.values()
    compiled = {}
    for column, regex in patterns:
        compiled.setdefault(column, []).append(re.compile(regex))
    reader = csv.reader(stream, strict=True)
    issues = []
    line = 1
    try:
        header = next(reader, [])
        header = [column.strip().removeprefix("\ufeff") for column in header]
        if not header or not any(header):
            return [Issue(1, "Missing header", "missing_header")]
        if any(not column for column in header):
            return [Issue(1, f"Blank column name at position {position}", "blank_column_name") for position, column in enumerate(header, 1) if not column]
        seen_columns = set()
        duplicate_columns = []
        for column in header:
            if column in seen_columns:
                if column not in duplicate_columns:
                    duplicate_columns.append(column)
            else:
                seen_columns.add(column)

        if duplicate_columns:
            return [
                Issue(1, f"Duplicate column name: {column}", "duplicate_column_name", column)
                for column in dict.fromkeys(header)
                if column in duplicate_columns
            ]
        for column in sorted(set(required + unique).union(compiled, *unique_together) - set(header)):
            issues.append(Issue(1, f"Missing column: {column}", "missing_column", column))
        if issues:
            return issues
        lookup = {column: index for index, column in enumerate(header)}
        unique = tuple(dict.fromkeys([*unique, *(column for column in unique_if_present if column in lookup)]))
        checks = {column: check for column, check in (checks or {}).items() if column in lookup}
        seen = {column: {} for column in unique}
        seen_together = {columns: {} for columns in unique_together}

        while True:
            line = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            if not row:
                continue
            if len(row) != len(header):
                issues.append(Issue(line, f"Expected {len(header)} cells; got {len(row)}", "row_length_mismatch"))
                continue
            for column in required:
                if not row[lookup[column]].strip():
                    issues.append(Issue(line, f"Required value is blank: {column}", "required_blank", column))
            for column in unique:
                value = row[lookup[column]].strip()
                if not value:
                    continue
                key = (normalize or {}).get(column, str)(value)
                previous = seen[column].setdefault(key, line)
                if previous != line:
                    issues.append(Issue(line, f"Duplicate value in {column} (first seen on line {previous})",
                                        "duplicate_value", column))
            for columns in unique_together:
                values = tuple(row[lookup[column]].strip() for column in columns)
                if not all(values):
                    continue
                previous = seen_together[columns].setdefault(values, line)
                if previous != line:
                    names = ", ".join(columns)
                    issues.append(Issue(line, f"Duplicate values in {names} (first seen on line {previous})",
                                        "duplicate_combination"))
            for column, regexes in compiled.items():
                value = row[lookup[column]].strip()
                if value and not all(regex.fullmatch(value) for regex in regexes):
                    issues.append(Issue(line, f"Value does not match the pattern: {column}",
                                        "pattern_mismatch", column))
            for column, find_errors in checks.items():
                value = row[lookup[column]].strip()
                if value:
                    issues.extend(Issue(line, f"Invalid value in {column}: {error}", "invalid_value", column)
                                   for error in find_errors(value))
    except csv.Error as exc:
        issues.append(Issue(line, f"Invalid CSV: {exc}", "invalid_csv"))
    return issues
