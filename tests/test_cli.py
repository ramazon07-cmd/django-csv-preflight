import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib import metadata
from types import SimpleNamespace
from unittest.mock import patch

from csvpreflight.cli import check, main
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib import metadata
from pathlib import Path
from unittest.mock import patch

from csvpreflight.cli import main
from csvpreflight.core import Issue


class VersionTests(unittest.TestCase):
    def assert_version(self, expected):
        output = io.StringIO()
        with redirect_stdout(output), self.assertRaises(SystemExit) as raised:
            main(["--version"])
        self.assertEqual(raised.exception.code, 0)
        self.assertEqual(output.getvalue(), expected + "\n")

    def test_installed_version(self):
        with patch.object(metadata, "version", return_value="1.2.3") as version:
            self.assert_version("1.2.3")
            version.assert_called_once_with("django-csv-preflight")

    def test_uninstalled_version(self):
        with patch.object(metadata, "version", side_effect=metadata.PackageNotFoundError):
            self.assert_version("unknown")


class StdinTests(unittest.TestCase):
    def run_stdin(self, data, *args):
        fake_stdin = SimpleNamespace(buffer=io.BytesIO(data))
        stdout = io.StringIO()
        stderr = io.StringIO()
        with patch.object(sys, "stdin", fake_stdin), redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(["-", *args])
        self.assertFalse(fake_stdin.buffer.closed)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_valid_csv(self):
        data = b"\xef\xbb\xbfstudent_id,name\nS01,Ali\n"
        code, stdout, stderr = self.run_stdin(data, "--required", "name", "--unique", "student_id")
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "CSV passed.\n")
        self.assertEqual(stderr, "")

    def test_csv_with_issues(self):
        data = b"student_id,name\nS01,Ali\nS02, \nS01,Bob\n"
        code, stdout, stderr = self.run_stdin(data, "--required", "name", "--unique", "student_id")
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(
            stderr,
            "Line 3: Required value is blank: name\n"
            "Line 4: Duplicate value in student_id (first seen on line 2)\n",
        )

    def test_multiline_cell(self):
        data = b'student_id,name\r\nS01,"Ali\r\nVali"\r\nS02,\r\n'
        code, stdout, stderr = self.run_stdin(data, "--required", "name")
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "Line 4: Required value is blank: name\n")

    def test_multiline_cell_preserves_crlf(self):
        data = b'student_id,name\r\nS01,"Ali\r\nVali"\r\n'
        seen = []

        def record(value):
            seen.append(value)
            return []

        fake_stdin = SimpleNamespace(buffer=io.BytesIO(data))
        with patch.object(sys, "stdin", fake_stdin):
            issues = check("-", checks={"name": record})
        self.assertEqual(issues, [])
        self.assertEqual(seen, ["Ali\r\nVali"])
        self.assertFalse(fake_stdin.buffer.closed)

    def test_invalid_utf8(self):
        code, stdout, stderr = self.run_stdin(b"student_id,name\nS01,\xff\xfe\n")
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertTrue(stderr.startswith("Could not read CSV: "), stderr)
class OutputTests(unittest.TestCase):
    def run_main(self, *arguments, issues=()):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with patch("csvpreflight.cli.check", return_value=list(issues)), redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(["students.csv", *arguments])
        return result, stdout.getvalue(), stderr.getvalue()

    def test_text_output_is_unchanged(self):
        result, stdout, stderr = self.run_main(
            issues=[Issue(3, "Required value is blank: name", "required_blank", "name")]
        )
        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "Line 3: Required value is blank: name\n")

    def test_json_valid_output(self):
        result, stdout, stderr = self.run_main("--format", "json")
        self.assertEqual(result, 0)
        self.assertEqual(json.loads(stdout), {"valid": True, "issues": []})
        self.assertEqual(stderr, "")

    def test_json_invalid_output_contains_issue_fields(self):
        result, stdout, stderr = self.run_main(
            "--format", "json",
            issues=[Issue(3, "Required value is blank: name", "required_blank", "name")]
        )
        self.assertEqual(result, 1)
        self.assertEqual(json.loads(stdout), {
            "valid": False,
            "issues": [{
                "line": 3,
                "code": "required_blank",
                "column": "name",
                "message": "Required value is blank: name",
            }],
        })
        self.assertEqual(stderr, "")

    def test_json_with_issue_constructed_without_metadata(self):
        result, stdout, stderr = self.run_main("--format", "json", issues=[Issue(2, "message")])
        self.assertEqual(result, 1)
        self.assertEqual(json.loads(stdout), {
            "valid": False,
            "issues": [{"line": 2, "code": None, "column": None, "message": "message"}],
        })
        self.assertEqual(stderr, "")

    def test_json_read_error_keeps_empty_stdout_and_exit_two(self):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with patch("csvpreflight.cli.check", side_effect=OSError("not found")), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(["students.csv", "--format", "json"])
        self.assertEqual(result, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertTrue(stderr.getvalue().startswith("Could not read CSV: "))

    def test_json_with_unique_together_and_pattern(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "students.csv"
            path.write_text("id,day\nS01,Mon\nS02,Tue\nS02,Tue\n", encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = main([str(path), "--format", "json", "--unique-together", "id", "day",
                               "--pattern", "day", "Mon"])
        self.assertEqual(result, 1)
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(json.loads(stdout.getvalue()), {
            "valid": False,
            "issues": [
                {"line": 3, "code": "pattern_mismatch", "column": "day",
                 "message": "Value does not match the pattern: day"},
                {"line": 4, "code": "duplicate_combination", "column": None,
                 "message": "Duplicate values in id, day (first seen on line 3)"},
                {"line": 4, "code": "pattern_mismatch", "column": "day",
                 "message": "Value does not match the pattern: day"},
            ],
        })

    def test_json_duplicate_headers_identifies_each_column_in_header_order(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "students.csv"
            path.write_text("id,name,name,id\n", encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = main([str(path), "--format", "json"])
        self.assertEqual(result, 1)
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(json.loads(stdout.getvalue()), {
            "valid": False,
            "issues": [
                {"line": 1, "code": "duplicate_column_name", "column": "id",
                 "message": "Duplicate column name: id"},
                {"line": 1, "code": "duplicate_column_name", "column": "name",
                 "message": "Duplicate column name: name"},
            ],
        })
