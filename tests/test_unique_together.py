import io
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from csvpreflight.cli import main
from csvpreflight.core import validate

MARKS = str(Path(__file__).parent.parent / "examples" / "marks.csv")


class UniqueTogetherTests(unittest.TestCase):
    def check(self, text, *groups, **rules):
        return [str(issue) for issue in validate(io.StringIO(text, newline=""), unique_together=groups, **rules)]

    def test_repeated_pair(self):
        self.assertEqual(self.check("id,day\n1,Mon\n 1 , Mon \n1,Mon\n", ("id", "day")),
                         ["Line 3: Duplicate values in id, day (first seen on line 2)",
                          "Line 4: Duplicate values in id, day (first seen on line 2)"])

    def test_only_one_of_the_two_repeats(self):
        self.assertEqual(self.check("id,day\n1,Mon\n1,Tue\n2,Mon\n", ("id", "day")), [])

    def test_row_with_a_blank_is_skipped(self):
        self.assertEqual(self.check("id,day\n1,\n1, \n,Mon\n,Mon\n", ("id", "day")), [])

    def test_missing_column_is_named_once(self):
        for required in ([], ["day"]):
            with self.subTest(required=required):
                self.assertEqual(self.check("id,mark\n1,5\n", ("id", "day"), ("day", "mark"), required=required),
                                 ["Line 1: Missing column: day"])

    def test_two_groups_next_to_unique(self):
        # Line 5 has two values of line 2, but in other columns.
        self.assertEqual(self.check("a,b,c\n1,2,3\n1,2,4\n5,2,4\n2,3,6\n", ("a", "b"), ("b", "c"), unique=["c"]),
                         ["Line 3: Duplicate values in a, b (first seen on line 2)",
                          "Line 4: Duplicate value in c (first seen on line 3)",
                          "Line 4: Duplicate values in b, c (first seen on line 3)"])

    def test_same_group_twice_is_checked_once(self):
        issues = self.check("id,day\n1,Mon\n1,Mon\n", ("id", "day"), ("id", "day"), ("day", "id"))
        self.assertEqual(len(issues), 1, issues)

    def test_commas_in_names_and_values(self):
        # Joined with a comma, lines 2 and 3 would be the same.
        self.assertEqual(self.check('"Last, First",day\n"a,b",c\na,"b,c"\n"a,b",c\n', ("Last, First", "day")),
                         ["Line 4: Duplicate values in Last, First, day (first seen on line 2)"])


class UniqueTogetherOptionTests(unittest.TestCase):
    def run_main(self, *options):
        """Return the exit code and the lines printed to stderr."""
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            try:
                code = main([MARKS, *options])
            except SystemExit as exc:
                code = exc.code
        return code, stderr.getvalue().splitlines()

    def test_two_groups(self):
        self.assertEqual(self.run_main("--unique-together", "student_id", "date", "--unique-together", "date", "mark"),
                         (1, ["Line 5: Duplicate values in student_id, date (first seen on line 2)"]))

    def test_comma_in_a_name(self):
        self.assertEqual(self.run_main("--unique-together", "Last, First", "date"),
                         (1, ["Line 1: Missing column: Last, First"]))

    def test_group_needs_two_different_columns(self):
        for group in (["date"], ["date", "date"]):
            with self.subTest(group=group):
                code, lines = self.run_main("--unique-together", *group)
                self.assertEqual(code, 2)
                self.assertIn("argument --unique-together: expected two or more different columns", lines[-1])
