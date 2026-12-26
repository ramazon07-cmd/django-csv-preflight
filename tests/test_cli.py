import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib import metadata
from pathlib import Path
from unittest.mock import patch

from csvpreflight.cli import main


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


class MaxIssuesTests(unittest.TestCase):
    def run_main(self, *options, blank_names=5):
        """Return the exit code, stdout and stderr lines for a file with that many blank names."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "students.csv"
            path.write_text("id,name\n" + "1,\n" * blank_names, encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = main([str(path), "--required", "name", *options])
        return code, stdout.getvalue(), stderr.getvalue().splitlines()

    def blank_name_lines(self, count):
        return [f"Line {line}: Required value is blank: name" for line in range(2, count + 2)]

    def test_more_issues_than_the_limit(self):
        self.assertEqual(self.run_main("--max-issues", "2"),
                         (1, "", [*self.blank_name_lines(2), "3 more issue(s) not shown."]))

    def test_no_more_issues_than_the_limit(self):
        for limit in ("5", "6"):
            with self.subTest(limit=limit):
                self.assertEqual(self.run_main("--max-issues", limit), (1, "", self.blank_name_lines(5)))

    def test_every_issue_is_printed_without_the_option(self):
        self.assertEqual(self.run_main(), (1, "", self.blank_name_lines(5)))

    def test_valid_file(self):
        self.assertEqual(self.run_main("--max-issues", "2", blank_names=0), (0, "CSV passed.\n", []))

    def test_limit_must_be_a_positive_whole_number(self):
        for limit in ("0", "-1", "two", "1.5"):
            stderr = io.StringIO()
            with self.subTest(limit=limit), redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as raised:
                    main(["students.csv", "--max-issues", limit])
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("--max-issues: must be a whole number of 1 or more", stderr.getvalue())
