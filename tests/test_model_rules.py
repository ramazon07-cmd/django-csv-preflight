import io
import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

VALID_ROW = {"student_id": "S01", "name": "Demo One", "grade": "9", "language": "uz", "joined": "2026-09-01"}


def define_models():
    from django.db import models

    class ListField(models.Field):
        """Fails on bad text the way the PostgreSQL ArrayField does."""

        def to_python(self, value):
            return [int(item) for item in json.loads(value)]

    class School(models.Model):
        name = models.CharField(max_length=40)

        class Meta:
            app_label = "csvpreflight"

    class Student(models.Model):
        student_id = models.CharField(max_length=5, unique=True)
        name = models.CharField(max_length=40)
        grade = models.PositiveSmallIntegerField()
        language = models.CharField(max_length=2, choices=[("uz", "Uzbek"), ("en", "English")])
        joined = models.DateField()
        email = models.EmailField(blank=True)
        passport = models.CharField(max_length=9, unique=True, null=True, blank=True)
        scores = ListField(blank=True)
        is_active = models.BooleanField(default=True)
        slug = models.SlugField(editable=False)
        school = models.ForeignKey(School, on_delete=models.CASCADE)
        created_at = models.DateTimeField(auto_now_add=True)

        class Meta:
            app_label = "csvpreflight"


# These settings have no database, so a rule that runs a query fails the test.
@unittest.skipUnless(find_spec("django"), "Django is not installed")
class ModelRulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import django
        from django.conf import settings

        if not settings.configured:
            settings.configure(INSTALLED_APPS=["csvpreflight"])
            django.setup()
        define_models()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "students.csv"

    def run_command(self, *rows, model="csvpreflight.Student", **options):
        """Return the error, if any, and the lines printed for a CSV made from ``rows``."""
        from django.core.management import CommandError, call_command

        lines = [",".join(rows[0]), *(",".join(row.values()) for row in rows)]
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        output = io.StringIO()
        try:
            call_command("csv_preflight", str(self.path), model=model, stdout=output, stderr=output, **options)
        except CommandError as error:
            return error, output.getvalue().splitlines()
        return None, output.getvalue().splitlines()

    def run_json_command(self, *rows, model="csvpreflight.Student", **options):
        """Return the error and separate streams for a CSV made from ``rows``."""
        from django.core.management import call_command
        from django.core.management.base import CommandError

        lines = [",".join(rows[0]), *(",".join(row.values()) for row in rows)]
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        stdout = io.StringIO()
        stderr = io.StringIO()
        try:
            call_command("csv_preflight", str(self.path), model=model, stdout=stdout, stderr=stderr,
                         format="json", **options)
        except CommandError as error:
            return error, stdout.getvalue(), stderr.getvalue()
        return None, stdout.getvalue(), stderr.getvalue()

    def test_file_with_only_required_columns_passes(self):
        self.assertEqual(self.run_command(VALID_ROW), (None, ["CSV passed."]))

    def test_missing_required_columns(self):
        error, lines = self.run_command({"student_id": "S01", "name": "Demo One"})
        self.assertEqual(error.returncode, 1)
        self.assertEqual(lines, ["Line 1: Missing column: grade",
                                 "Line 1: Missing column: joined",
                                 "Line 1: Missing column: language"])

    def test_invalid_values(self):
        invalid = [("student_id", "S000001"), ("grade", "ninth"), ("language", "xx"), ("joined", "01.09.2026"),
                   ("email", "demo@example"), ("scores", "five"), ("scores", "5")]
        for column, value in invalid:
            with self.subTest(column=column, value=value):
                error, lines = self.run_command(VALID_ROW | {column: value})
                self.assertEqual(error.returncode, 1)
                self.assertEqual(len(lines), 1, lines)
                self.assertTrue(lines[0].startswith(f"Line 2: Invalid value in {column}: "), lines)

    def test_blank_required_value_is_reported_once(self):
        _, lines = self.run_command(VALID_ROW | {"grade": ""})
        self.assertEqual(lines, ["Line 2: Required value is blank: grade"])

    def test_blank_optional_value_passes(self):
        self.assertEqual(self.run_command(VALID_ROW | {"email": ""}), (None, ["CSV passed."]))

    def test_unique_field(self):
        _, lines = self.run_command(VALID_ROW, VALID_ROW)
        self.assertEqual(lines, ["Line 3: Duplicate value in student_id (first seen on line 2)"])

    def test_foreign_key_column_is_not_checked(self):
        self.assertEqual(self.run_command(VALID_ROW | {"school": "Demo School"}), (None, ["CSV passed."]))

    def test_pattern(self):
        _, lines = self.run_command(VALID_ROW, pattern=[["language", "[a-z]{3}"]])
        self.assertEqual(lines, ["Line 2: Value does not match the pattern: language"])

    def test_broken_pattern_is_found_before_the_file_is_opened(self):
        from django.core.management import CommandError, call_command

        with self.assertRaisesRegex(CommandError, "invalid pattern for name: ") as raised:
            call_command("csv_preflight", str(self.path), pattern=[["name", "("]])
        self.assertEqual(raised.exception.returncode, 2)

    def test_options_add_to_model_rules(self):
        _, lines = self.run_command(VALID_ROW | {"email": ""}, required=["email"], unique=["city"])
        self.assertEqual(lines, ["Line 1: Missing column: city"])
        _, lines = self.run_command(VALID_ROW | {"email": ""}, required=["email"])
        self.assertEqual(lines, ["Line 2: Required value is blank: email"])
        _, lines = self.run_command(VALID_ROW, VALID_ROW | {"student_id": "S02"}, unique_together=[["name", "joined"]])
        self.assertEqual(lines, ["Line 3: Duplicate values in name, joined (first seen on line 2)"])

    def test_field_with_database_default_is_optional(self):
        import django
        from django.db import models

        if django.VERSION < (5, 0):
            self.skipTest("db_default needs Django 5.0")

        class Badge(models.Model):
            name = models.CharField(max_length=9)
            color = models.CharField(max_length=9, db_default="blue")

            class Meta:
                app_label = "csvpreflight"

        self.assertEqual(self.run_command({"name": "Demo"}, model="csvpreflight.Badge"), (None, ["CSV passed."]))

    def test_unknown_model(self):
        for label in ("Student", "csvpreflight.Teacher", "school.Student", "apps.school.Student"):
            with self.subTest(label=label):
                error, _ = self.run_command(VALID_ROW, model=label)
                self.assertIn(f"Unknown model: {label}", str(error))
                self.assertEqual(error.returncode, 2)

    def test_json_valid_file(self):
        error, stdout, stderr = self.run_json_command(VALID_ROW)
        self.assertIsNone(error)
        self.assertEqual(json.loads(stdout), {"valid": True, "issues": []})
        self.assertEqual(stderr, "")

    def test_json_model_issue_has_invalid_value_code(self):
        error, stdout, stderr = self.run_json_command(VALID_ROW | {"grade": "ninth"})
        self.assertEqual(error.returncode, 1)
        payload = json.loads(stdout)
        self.assertFalse(payload["valid"])
        self.assertEqual(payload["issues"][0]["code"], "invalid_value")
        self.assertEqual(payload["issues"][0]["column"], "grade")
        self.assertEqual(stderr, "")

    def test_json_read_error_has_empty_stdout_and_exit_two(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError

        missing = self.path.parent / "missing.csv"
        stdout = io.StringIO()
        stderr = io.StringIO()
        with self.assertRaises(CommandError) as raised:
            call_command("csv_preflight", str(missing), format="json", stdout=stdout, stderr=stderr)
        self.assertEqual(raised.exception.returncode, 2)
        self.assertEqual(stdout.getvalue(), "")
