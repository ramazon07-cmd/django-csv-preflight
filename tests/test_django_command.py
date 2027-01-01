import io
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

    def test_ignore_case_is_forwarded(self):
        self.path.write_text("email\nAli@example.com\nali@example.com\n", encoding="utf-8")
        self.run_command(unique=["email"])
        self.assertEqual(self.stdout.getvalue(), "CSV passed.\n")
        self.stdout.truncate(0)
        self.stdout.seek(0)
        error = self.run_failing_command(unique=["email"], ignore_case=True)
        self.assertEqual(str(error), "1 issue(s) found.")
        self.assertIn("Duplicate value in email", self.stderr.getvalue())
