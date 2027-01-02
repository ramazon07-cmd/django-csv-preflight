import io
import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path


@unittest.skipUnless(find_spec("django"), "Django is not installed")
class DjangoCommandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import django
        from django.conf import settings

        settings.configure(INSTALLED_APPS=["csvpreflight"])
        django.setup()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "students.csv"
        self.stdout = io.StringIO()
        self.stderr = io.StringIO()

    def run_command(self, **options):
        from django.core.management import call_command

        call_command("csv_preflight", str(self.path),
                     stdout=self.stdout, stderr=self.stderr, **options)

    def run_failing_command(self, **options):
        from django.core.management import CommandError

        with self.assertRaises(CommandError) as caught:
            self.run_command(**options)
        self.assertEqual(self.stdout.getvalue(), "")
        return caught.exception

    def test_valid_file(self):
        self.path.write_text("id,name\n1,Ali\n", encoding="utf-8")
        self.run_command(required=["name"], unique=["id"])
        self.assertEqual(self.stdout.getvalue(), "CSV passed.\n")
        self.assertEqual(self.stderr.getvalue(), "")

    def test_force_color_abbreviations_keep_working_from_argv(self):
        from csvpreflight.management.commands.csv_preflight import Command

        self.path.write_text("id,name\n1,Ali\n", encoding="utf-8")
        for option in ("--f", "--fo", "--for", "--forc", "--force-color"):
            with self.subTest(option=option):
                stdout, stderr = io.StringIO(), io.StringIO()
                command = Command(stdout=stdout, stderr=stderr)
                command.run_from_argv(["manage.py", "csv_preflight", str(self.path), option])
                self.assertEqual(stdout.getvalue(), "CSV passed.\n")
                self.assertEqual(stderr.getvalue(), "")
                parsed = command.create_parser("manage.py", "csv_preflight").parse_args([str(self.path), option])
                self.assertTrue(parsed.force_color)
                self.assertEqual(parsed.format, "text")

    def test_force_color_abbreviation_conflicts_with_no_color(self):
        from csvpreflight.management.commands.csv_preflight import Command

        self.path.write_text("id,name\n1,Ali\n", encoding="utf-8")
        command = Command(stdout=self.stdout, stderr=self.stderr)
        with self.assertRaises(SystemExit) as caught:
            command.run_from_argv(["manage.py", "csv_preflight", str(self.path), "--fo", "--no-color"])
        self.assertEqual(caught.exception.code, 1)
        self.assertIn("The --no-color and --force-color options can't be used together.", self.stderr.getvalue())
        self.assertEqual(self.stdout.getvalue(), "")

    def test_force_color_abbreviations_respect_allow_abbrev_false(self):
        from csvpreflight.management.commands.csv_preflight import Command

        parser = Command().create_parser("manage.py", "csv_preflight", allow_abbrev=False)
        options, unknown = parser.parse_known_args([str(self.path), "--fo"])
        self.assertEqual(unknown, ["--fo"])
        self.assertFalse(options.force_color)
        options = parser.parse_args([str(self.path), "--force-color", "--format", "json"])
        self.assertTrue(options.force_color)
        self.assertEqual(options.format, "json")

    def test_format_json_works_with_force_color_abbreviation_from_argv(self):
        from csvpreflight.management.commands.csv_preflight import Command

        self.path.write_text("id,name\n1,\n", encoding="utf-8")
        for format_args in (("--format", "json"), ("--format=json",), ("--form", "json")):
            with self.subTest(format_args=format_args):
                stdout, stderr = io.StringIO(), io.StringIO()
                command = Command(stdout=stdout, stderr=stderr)
                with self.assertRaises(SystemExit) as caught:
                    command.run_from_argv([
                        "manage.py", "csv_preflight", str(self.path), "--fo", *format_args, "--required", "name"
                    ])
                self.assertEqual(caught.exception.code, 1)
                self.assertEqual(json.loads(stdout.getvalue()), {
                    "valid": False,
                    "issues": [{"line": 2, "code": "required_blank", "column": "name",
                                "message": "Required value is blank: name"}],
                })
                self.assertIn("1 issue(s) found.", stderr.getvalue())

    def test_two_issues(self):
        self.path.write_text("id,name\n1,Ali\n1,\n", encoding="utf-8")
        error = self.run_failing_command(required=["name"], unique=["id"])
        self.assertEqual(str(error), "2 issue(s) found.")
        self.assertEqual(error.returncode, 1)
        self.assertEqual(len(self.stderr.getvalue().splitlines()), 2)

    def test_missing_file(self):
        error = self.run_failing_command()
        self.assertIn("Could not read CSV", str(error))
        self.assertEqual(error.returncode, 2)

    def test_json_with_unique_together_and_pattern(self):
        from django.core.management import CommandError

        self.path.write_text("id,day\nS01,Mon\nS02,Tue\nS02,Tue\n", encoding="utf-8")
        with self.assertRaises(CommandError) as caught:
            self.run_command(format="json", unique_together=[["id", "day"]], pattern=[["day", "Mon"]])
        self.assertEqual(caught.exception.returncode, 1)
        self.assertEqual(self.stderr.getvalue(), "")
        self.assertEqual(json.loads(self.stdout.getvalue()), {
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
