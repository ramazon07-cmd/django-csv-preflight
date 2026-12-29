import io
import unittest
from contextlib import redirect_stdout
from importlib import metadata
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


class DelimiterTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "sample.csv"

    def run_cli(self, contents, *options):
        from contextlib import redirect_stderr

        self.path.write_text(contents, encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main([str(self.path), "--required", "name", "--unique", "id", *options])
        self.assertEqual(self.path.read_text(encoding="utf-8"), contents)
        return result, stdout.getvalue(), stderr.getvalue()

    def test_default_comma(self):
        self.assertEqual(self.run_cli("id,name\n1,Demo\n"), (0, "CSV passed.\n", ""))

    def test_semicolon_and_quoted_values(self):
        self.assertEqual(self.run_cli('id;name\n1;"Demo; Name"\n', "--delimiter", ";"), (0, "CSV passed.\n", ""))

    def test_tab_and_duplicate_values(self):
        self.assertEqual(self.run_cli("id\tname\n1\tDemo\n", "--delimiter", "tab"), (0, "CSV passed.\n", ""))
        status, _, errors = self.run_cli("id\tname\n1\tDemo\n1\t\n", "--delimiter", "tab")
        self.assertEqual(status, 1)
        self.assertIn("Line 3: Required value is blank: name", errors)
        self.assertIn("Line 3: Duplicate value in id (first seen on line 2)", errors)

    def test_invalid_delimiters_exit_two(self):
        for delimiter in (";;", "", "tabs", '"', "\n", "\r", "\r\n"):
            with self.subTest(delimiter=delimiter):
                status, stdout, errors = self.run_cli("id,name\n1,Demo\n", "--delimiter", delimiter)
                self.assertEqual((status, stdout), (2, ""))
                self.assertIn("Delimiter must be one character or the word tab", errors)

    def test_django_command_shared_options(self):
        from importlib.util import find_spec

        if find_spec("django") is None:
            self.skipTest("Django is not installed")
        import django
        from django.conf import settings
        from django.core.management import CommandError, call_command

        if not settings.configured:
            settings.configure(INSTALLED_APPS=["csvpreflight"])
            django.setup()
        for separator, argument in ((",", []), (";", ["--delimiter", ";"]), ("\t", ["--delimiter", "tab"])):
            with self.subTest(separator=separator):
                contents = f"id{separator}name\n1{separator}Demo\n"
                self.path.write_text(contents, encoding="utf-8")
                output = io.StringIO()
                call_command("csv_preflight", str(self.path), "--required", "name", *argument, stdout=output)
                self.assertEqual(output.getvalue(), "CSV passed.\n")
                self.assertEqual(self.path.read_text(encoding="utf-8"), contents)
        for delimiter in (";;", "", '"', "\n", "\r", "\r\n"):
            with self.subTest(delimiter=delimiter):
                with self.assertRaises(CommandError) as raised:
                    call_command("csv_preflight", str(self.path), delimiter=delimiter)
                self.assertEqual(raised.exception.returncode, 2)
                self.assertIn("Delimiter must be one character or the word tab", str(raised.exception))
