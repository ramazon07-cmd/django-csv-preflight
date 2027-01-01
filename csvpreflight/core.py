"""Read-only CSV validation."""
import csv
from dataclasses import dataclass


@dataclass(frozen=True)
class Issue:
    line: int
    message: str

    def __str__(self):
        return f"Line {self.line}: {self.message}"


def validate(stream, *, required=(), unique=(), unique_if_present=(), checks=None, normalize=None, ignore_case=False):
    """Return issues with physical start-line numbers. Column names are case-sensitive.

    Columns in ``required`` and ``unique`` must be in the file. ``unique_if_present`` and
    ``checks`` skip columns that are not. ``checks`` maps a column to a function that takes
    a trimmed value, never a blank one, and returns a list of error messages.
    With ``ignore_case``, string uniqueness keys are compared using casefold().
    """
    required = tuple(dict.fromkeys(required))
    unique = tuple(dict.fromkeys(unique))
    reader = csv.reader(stream, strict=True)
    issues = []
    line = 1
    try:
        header = next(reader, [])
        header = [column.strip().removeprefix("\ufeff") for column in header]
        if not header or not any(header):
            return [Issue(1, "Missing header")]
        if any(not column for column in header):
            return [Issue(1, "Blank column name")]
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
                Issue(1, f"Duplicate column name: {column}")
                for column in dict.fromkeys(header)
                if column in duplicate_columns
            ]
        for column in sorted(set(required + unique) - set(header)):
            issues.append(Issue(1, f"Missing column: {column}"))
        if issues:
            return issues
        lookup = {column: index for index, column in enumerate(header)}
        unique = tuple(dict.fromkeys([*unique, *(column for column in unique_if_present if column in lookup)]))
        checks = {column: check for column, check in (checks or {}).items() if column in lookup}
        seen = {column: {} for column in unique}

        while True:
            line = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            if not row:
                continue
            if len(row) != len(header):
                issues.append(Issue(line, f"Expected {len(header)} cells; got {len(row)}"))
                continue
            for column in required:
                if not row[lookup[column]].strip():
                    issues.append(Issue(line, f"Required value is blank: {column}"))
            for column in unique:
                value = row[lookup[column]].strip()
                if not value:
                    continue
                key = (normalize or {}).get(column, str)(value)
                if ignore_case and isinstance(key, str):
                    key = key.casefold()
                previous = seen[column].setdefault(key, line)
                if previous != line:
                    issues.append(Issue(line, f"Duplicate value in {column} (first seen on line {previous})"))
            for column, find_errors in checks.items():
                value = row[lookup[column]].strip()
                if value:
                    issues.extend(Issue(line, f"Invalid value in {column}: {error}") for error in find_errors(value))
    except csv.Error as exc:
        issues.append(Issue(line, f"Invalid CSV: {exc}"))
    return issues
