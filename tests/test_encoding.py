import io
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from csvpreflight.cli import check


class EncodingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "notes.csv"

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "csvpreflight.cli", str(self.path), *args],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )

    def test_cp1251_is_read_without_changing_the_file(self):
        original = "name\nПример\n".encode("cp1251")
        self.path.write_bytes(original)
        result = self.run_cli("--encoding", "cp1251", "--required", "name")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CSV passed.", result.stdout)
        self.assertEqual(self.path.read_bytes(), original)

    def test_default_accepts_utf8_with_or_without_bom(self):
        for encoding in ("utf-8", "utf-8-sig"):
            with self.subTest(encoding=encoding):
                self.path.write_text("name\nПример\n", encoding=encoding)
                result = self.run_cli("--required", "name")
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_unknown_or_non_text_encoding_exits_two(self):
        self.path.write_text("name\nDemo\n", encoding="utf-8")
        for encoding in ("not-a-codec", "base64_codec"):
            with self.subTest(encoding=encoding):
                result = self.run_cli("--encoding", encoding)
                self.assertEqual(result.returncode, 2)
                self.assertIn(f"Unknown or unsupported text encoding: {encoding}", result.stderr)

    def test_unrelated_lookup_errors_are_not_misreported(self):
        self.path.write_text("name\nDemo\n", encoding="utf-8")
        with patch("csvpreflight.cli.validate", side_effect=KeyError("unrelated")):
            with self.assertRaises(KeyError):
                check(self.path)


@unittest.skipUnless(find_spec("django"), "Django is not installed")
class DjangoEncodingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import django
        from django.conf import settings

        if not settings.configured:
            settings.configure(INSTALLED_APPS=["csvpreflight"])
            django.setup()

    def test_django_encoding_and_unknown_name(self):
        from django.core.management import CommandError, call_command

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notes.csv"
            path.write_bytes("name\nПример\n".encode("cp1251"))
            output = io.StringIO()
            call_command("csv_preflight", str(path), encoding="cp1251", required=["name"], stdout=output)
            self.assertIn("CSV passed.", output.getvalue())
            with self.assertRaises(CommandError) as raised:
                call_command("csv_preflight", str(path), encoding="not-a-codec")
            self.assertEqual(raised.exception.returncode, 2)
            self.assertIn("Unknown or unsupported text encoding: not-a-codec", str(raised.exception))
