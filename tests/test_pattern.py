import io
import re
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from csvpreflight.cli import main
from csvpreflight.core import validate

IDS = str(Path(__file__).parent.parent / "examples" / "ids.csv")


class PatternTests(unittest.TestCase):
    def check(self, text, *patterns, **rules):
        return [str(issue) for issue in validate(io.StringIO(text, newline=""), patterns=patterns, **rules)]

    def test_match(self):
        self.assertEqual(self.check("id\nS01\n S02 \n", ("id", r"S\d{2}")), [])

    def test_whole_value_has_to_match(self):
        self.assertEqual(self.check("id\nS013\nXS01\n", ("id", r"S\d{2}")),
                         ["Line 2: Value does not match the pattern: id",
                          "Line 3: Value does not match the pattern: id"])

    def test_blank_value_is_skipped(self):
        self.assertEqual(self.check("id,name\n,Ali\n  ,Vali\n", ("id", r"S\d{2}")), [])

    def test_missing_column_is_named_once(self):
        for required in ([], ["id"]):
            with self.subTest(required=required):
                self.assertEqual(self.check("name\nAli\n", ("id", "S.+"), ("id", ".{3}"), required=required),
                                 ["Line 1: Missing column: id"])

    def test_two_patterns_for_one_column(self):
        # Line 2 matches both, lines 3 and 4 match one of them, line 5 matches none and is reported once.
        self.assertEqual(self.check("id\nS01\nS1\nT01\n2\n", ("id", "S.+"), ("id", ".{3}")),
                         [f"Line {line}: Value does not match the pattern: id" for line in (3, 4, 5)])

    def test_broken_pattern(self):
        with self.assertRaises(re.error):
            self.check("id\nS01\n", ("id", "("))


class PatternOptionTests(unittest.TestCase):
    def run_main(self, *arguments):
        """Return the exit code and the lines printed to stderr."""
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            try:
                code = main(arguments)
            except SystemExit as exc:
                code = exc.code
        return code, stderr.getvalue().splitlines()

    def test_two_columns(self):
        self.assertEqual(self.run_main(IDS, "--pattern", "student_id", r"S\d{2}", "--pattern", "name", "Demo One"),
                         (1, ["Line 3: Value does not match the pattern: student_id",
                              "Line 3: Value does not match the pattern: name"]))

    def test_broken_pattern_is_found_before_the_file_is_opened(self):
        for regex in ("S(", "S{99999999999}"):
            with self.subTest(regex=regex):
                code, lines = self.run_main("missing.csv", "--pattern", "student_id", regex)
                self.assertEqual(code, 2)
                self.assertIn("argument --pattern: invalid pattern for student_id: ", lines[-1])
