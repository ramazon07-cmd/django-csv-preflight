"""Render validation results for the command-line and Django interfaces."""
import json

from .core import Issue


def format_result(issues: list[Issue], output_format: str) -> str:
    """Return a validation result in the requested output format."""
    if output_format != "json":
        raise ValueError(f"Unsupported output format: {output_format}")
    return json.dumps({
        "valid": not issues,
        "issues": [
            {
                "line": issue.line,
                "code": issue.code,
                "column": issue.column,
                "message": issue.message,
            }
            for issue in issues
        ],
    })
