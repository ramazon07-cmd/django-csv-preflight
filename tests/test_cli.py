import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib import metadata
from pathlib import Path
from unittest.mock import patch

from csvpreflight.cli import main


class UniqueCliTests(unittest.TestCase):
    def test_ignore_case_flag(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "emails.csv"
            path.write_text("email\nAli@example.com\nali@example.com\n", encoding="utf-8")
            for flags, expected in [([], 0), (["--ignore-case"], 1)]:
                with self.subTest(flags=flags):
                    stdout, stderr = io.StringIO(), io.StringIO()
                    with redirect_stdout(stdout), redirect_stderr(stderr):
                        result = main([str(path), "--unique", "email", *flags])
                    self.assertEqual(result, expected)
                    if expected:
                        self.assertIn("Duplicate value in email", stderr.getvalue())
                    else:
                        self.assertEqual(stdout.getvalue(), "CSV passed.\n")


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
