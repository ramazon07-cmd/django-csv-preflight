import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib import metadata
from types import SimpleNamespace
from unittest.mock import patch

from csvpreflight.cli import check, main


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
