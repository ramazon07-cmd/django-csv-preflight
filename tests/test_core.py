import io
import unittest
from dataclasses import FrozenInstanceError

from csvpreflight.core import Issue, validate


class IssueCompatibilityTests(unittest.TestCase):
    def test_two_argument_construction_and_text(self):
        for issue in (Issue(2, "message"), Issue(line=2, message="message")):
            with self.subTest(issue=issue):
                self.assertEqual((issue.line, issue.message), (2, "message"))
                self.assertIsNone(issue.code)
                self.assertIsNone(issue.column)
                self.assertEqual(str(issue), "Line 2: message")
                self.assertEqual(repr(issue), "Issue(line=2, message='message')")
                with self.assertRaises(FrozenInstanceError):
                    issue.line = 3

    def test_equality_and_hash_use_only_original_fields(self):
        original = Issue(1, "Missing column: id")
        generated = validate(io.StringIO("name\nAli\n"), unique=["id"])[0]
        different_metadata = Issue(1, "Missing column: id", "other_code", "other_column")

        self.assertEqual(original, generated)
        self.assertEqual(original, different_metadata)
        self.assertEqual(hash(original), hash(generated))
        self.assertEqual(hash(original), hash(different_metadata))
        self.assertEqual(len({original, generated, different_metadata}), 1)
        self.assertNotEqual(original, Issue(2, "Missing column: id"))
        self.assertNotEqual(original, Issue(1, "Different message"))


class ValidationTests(unittest.TestCase):
    def check(self, text, **kwargs):
        return validate(io.StringIO(text, newline=""), **kwargs)

    def test_valid(self):
        self.assertEqual(self.check("id,name\n1,Ali\n", required=["name"], unique=["id"]), [])

    def test_missing_header(self):
        self.assertEqual(self.check(""), [Issue(1, "Missing header", "missing_header")])
        
    def test_blank_column_position(self):
        issues = self.check("id,name,\n1,Ali,\n")
        self.assertEqual([str(issue) for issue in issues], ["Line 1: Blank column name at position 3"])
        self.assertEqual(issues[0].code, "blank_column_name")

    def test_multiple_blank_column_positions(self):
        issues = self.check("id,,name, \n1,,Ali,\n")
        self.assertEqual([str(issue) for issue in issues], ["Line 1: Blank column name at position 2", "Line 1: Blank column name at position 4"])
        self.assertEqual([issue.code for issue in issues], ["blank_column_name", "blank_column_name"])
        
    def test_missing_column(self):
        self.assertEqual(self.check("name\nAli\n", unique=["id"]),
                         [Issue(1, "Missing column: id", "missing_column", "id")])

    def test_duplicate_header(self):
        self.assertEqual(self.check("id,id\n"), [Issue(1, "Duplicate column name: id", "duplicate_column_name", "id")])

    def test_multiple_duplicate_headers(self):
        self.assertEqual(
            self.check("id,name,name,id\n"),
            [
                Issue(1, "Duplicate column name: id", "duplicate_column_name", "id"),
                Issue(1, "Duplicate column name: name", "duplicate_column_name", "name"),
            ],
        )

    def test_repeated_duplicate_header_reported_once(self):
        self.assertEqual(
            self.check("id,id,id\n"),
            [Issue(1, "Duplicate column name: id", "duplicate_column_name", "id")],
        )

    def test_blank_and_duplicate(self):
        self.assertEqual(self.check("id,name\n1,Ali\n2, \n 1 ,Bob\n", required=["name"], unique=["id"]),
                         [Issue(3, "Required value is blank: name", "required_blank", "name"),
                          Issue(4, "Duplicate value in id (first seen on line 2)", "duplicate_value", "id")])

    def test_multiline_row_numbers(self):
        self.assertEqual(self.check('id,name\n1,"Ali\nVali"\n2,\n', required=["name"]),
                         [Issue(4, "Required value is blank: name", "required_blank", "name")])

    def test_windows_line_endings_keep_row_numbers(self):
        self.assertEqual(
            self.check('id,name\r\n1,"Ali\r\nVali"\r\n2,\r\n', required=["name"]),
            [Issue(4, "Required value is blank: name", "required_blank", "name")],
        )

    def test_malformed_row(self):
        self.assertEqual(self.check("id,name\n1\n"),
                         [Issue(2, "Expected 2 cells; got 1", "row_length_mismatch")])

    def test_unclosed_quote(self):
        issues = self.check('id,name\n1,"oops')
        self.assertEqual(issues[0].line, 2)
        self.assertTrue(issues[0].message.startswith("Invalid CSV"))

    def test_check_reports_invalid_value(self):
        checks = {"grade": lambda value: [] if value.isdigit() else ["not a number"]}
        self.assertEqual(self.check("id,grade\n1, 9 \n2,ninth\n", checks=checks),
                         [Issue(3, "Invalid value in grade: not a number", "invalid_value", "grade")])

    def test_check_skips_blank_value_and_absent_column(self):
        checks = dict.fromkeys(["grade", "email"], lambda value: ["should not run"])
        self.assertEqual(self.check("id,grade\n1, \n", checks=checks), [])

    def test_unique_if_present(self):
        self.assertEqual(self.check("id\n1\n1\n", unique_if_present=["id", "email"]),
                         [Issue(3, "Duplicate value in id (first seen on line 2)", "duplicate_value", "id")])

    def test_blank_column_name(self):
        self.assertEqual(self.check("id,\n1,2\n"),
                         [Issue(1, "Blank column name at position 2", "blank_column_name")])

    def test_invalid_csv(self):
        issues = self.check('id,name\n1,"oops')
        self.assertEqual(issues[0].code, "invalid_csv")
        self.assertIsNone(issues[0].column)

    def test_generated_issue_metadata(self):
        cases = [
            ("", {}, "missing_header", None),
            ("id,\n", {}, "blank_column_name", None),
            ("id,id\n", {}, "duplicate_column_name", "id"),
            ("name\n", {"required": ["id"]}, "missing_column", "id"),
            ("id,name\n1\n", {}, "row_length_mismatch", None),
            ("id,name\n1,\n", {"required": ["name"]}, "required_blank", "name"),
            ("id\n1\n1\n", {"unique": ["id"]}, "duplicate_value", "id"),
            ("id,day\n1,Mon\n1,Mon\n", {"unique_together": [("id", "day")]},
             "duplicate_combination", None),
            ("id\ninvalid\n", {"patterns": [("id", r"\d+")]}, "pattern_mismatch", "id"),
            ("grade\nninth\n", {"checks": {"grade": lambda value: ["not a number"]}},
             "invalid_value", "grade"),
            ('id,name\n1,"oops', {}, "invalid_csv", None),
        ]
        for text, rules, code, column in cases:
            with self.subTest(code=code):
                issues = self.check(text, **rules)
                self.assertEqual(len(issues), 1)
                self.assertEqual((issues[0].code, issues[0].column), (code, column))
