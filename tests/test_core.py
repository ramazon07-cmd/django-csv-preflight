import io
import unittest

from csvpreflight.core import Issue, validate


class ValidationTests(unittest.TestCase):
    def check(self, text, **kwargs):
        return validate(io.StringIO(text, newline=""), **kwargs)

    def test_unique_ignore_case_is_optional_and_keeps_headers_case_sensitive(self):
        csv = "Email\nAli@example.com\n ali@example.com \nStraße\nSTRASSE\n"
        self.assertEqual(self.check(csv, unique=["Email"]), [])
        self.assertEqual(
            self.check(csv, unique=["Email"], ignore_case=True),
            [Issue(3, "Duplicate value in Email (first seen on line 2)"),
             Issue(5, "Duplicate value in Email (first seen on line 4)")],
        )
        self.assertEqual(self.check(csv, unique=["email"], ignore_case=True),
                         [Issue(1, "Missing column: email")])

    def test_valid(self):
        self.assertEqual(self.check("id,name\n1,Ali\n", required=["name"], unique=["id"]), [])

    def test_missing_header(self):
        self.assertEqual(self.check(""), [Issue(1, "Missing header")])

    def test_missing_column(self):
        self.assertEqual(self.check("name\nAli\n", unique=["id"]), [Issue(1, "Missing column: id")])

    def test_duplicate_header(self):
        self.assertEqual(self.check("id,id\n"), [Issue(1, "Duplicate column name: id")])

    def test_multiple_duplicate_headers(self):
        self.assertEqual(
            self.check("id,name,name,id\n"),
            [
                Issue(1, "Duplicate column name: id"),
                Issue(1, "Duplicate column name: name"),
            ],
        )

    def test_repeated_duplicate_header_reported_once(self):
        self.assertEqual(
            self.check("id,id,id\n"),
            [Issue(1, "Duplicate column name: id")],
        )

    def test_blank_and_duplicate(self):
        self.assertEqual(self.check("id,name\n1,Ali\n2, \n 1 ,Bob\n", required=["name"], unique=["id"]),
                         [Issue(3, "Required value is blank: name"),
                          Issue(4, "Duplicate value in id (first seen on line 2)")])

    def test_multiline_row_numbers(self):
        self.assertEqual(self.check('id,name\n1,"Ali\nVali"\n2,\n', required=["name"]),
                         [Issue(4, "Required value is blank: name")])

    def test_windows_line_endings_keep_row_numbers(self):
        self.assertEqual(
            self.check('id,name\r\n1,"Ali\r\nVali"\r\n2,\r\n', required=["name"]),
            [Issue(4, "Required value is blank: name")],
        )

    def test_malformed_row(self):
        self.assertEqual(self.check("id,name\n1\n"), [Issue(2, "Expected 2 cells; got 1")])

    def test_unclosed_quote(self):
        issues = self.check('id,name\n1,"oops')
        self.assertEqual(issues[0].line, 2)
        self.assertTrue(issues[0].message.startswith("Invalid CSV"))

    def test_check_reports_invalid_value(self):
        checks = {"grade": lambda value: [] if value.isdigit() else ["not a number"]}
        self.assertEqual(self.check("id,grade\n1, 9 \n2,ninth\n", checks=checks),
                         [Issue(3, "Invalid value in grade: not a number")])

    def test_check_skips_blank_value_and_absent_column(self):
        checks = dict.fromkeys(["grade", "email"], lambda value: ["should not run"])
        self.assertEqual(self.check("id,grade\n1, \n", checks=checks), [])

    def test_unique_if_present(self):
        self.assertEqual(self.check("id\n1\n1\n", unique_if_present=["id", "email"]),
                         [Issue(3, "Duplicate value in id (first seen on line 2)")])
