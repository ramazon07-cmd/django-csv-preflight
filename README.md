# Django CSV Preflight

**Catch bad CSV rows before they reach your database.**

Django CSV Preflight checks a CSV before you import it. It reports missing or duplicate headers, blank required values, duplicate IDs, and rows with the wrong number of fields. Each row-level issue points back to its physical line in the file. In a Django project it can also take the rules from your model.

**Python 3.10+ · No dependencies for the standalone CLI · [MIT license](LICENSE)**

## Try it in 30 seconds

```bash
git clone https://github.com/ramazon07-cmd/django-csv-preflight.git
cd django-csv-preflight
python3 -m csvpreflight.cli examples/students.csv --required name --unique student_id
```

```text
Line 3: Required value is blank: name
Line 4: Duplicate value in student_id (first seen on line 2)
```

Try [examples/valid.csv](examples/valid.csv) with the same flags for a passing run.

## Example files

| File | Command | Output |
| --- | --- | --- |
| [students.csv](examples/students.csv) | `python3 -m csvpreflight.cli examples/students.csv --required name --unique student_id` | `Line 3: Required value is blank: name`<br>`Line 4: Duplicate value in student_id (first seen on line 2)` |
| [valid.csv](examples/valid.csv) | `python3 -m csvpreflight.cli examples/valid.csv --required name --unique student_id` | `CSV passed.` |
| [duplicate_headers.csv](examples/duplicate_headers.csv) | `python3 -m csvpreflight.cli examples/duplicate_headers.csv` | `Line 1: Duplicate column name` |
| [blank_column_name.csv](examples/blank_column_name.csv) | `python3 -m csvpreflight.cli examples/blank_column_name.csv` | `Line 1: Blank column name` |
| [row_field_counts.csv](examples/row_field_counts.csv) | `python3 -m csvpreflight.cli examples/row_field_counts.csv` | `Line 2: Expected 2 cells; got 1`<br>`Line 3: Expected 2 cells; got 3` |
| [unclosed_quote.csv](examples/unclosed_quote.csv) | `python3 -m csvpreflight.cli examples/unclosed_quote.csv` | `Line 2: Invalid CSV: unexpected end of data` |

## Install

In your project's virtual environment, install from GitHub. This package is not on PyPI.

```bash
python -m pip install "git+https://github.com/ramazon07-cmd/django-csv-preflight.git"
csv-preflight path/to/students.csv --required name --unique student_id
```

### Use it with Django

```bash
python -m pip install "django-csv-preflight[django] @ git+https://github.com/ramazon07-cmd/django-csv-preflight.git"
```

Add `"csvpreflight"` to `INSTALLED_APPS`, then run:

```bash
python manage.py csv_preflight path/to/students.csv --required name --unique student_id
```

No models or migrations are needed. The command reads the file and reports issues; it does not import rows or check them against existing database records.

### Read a different encoding

The default is `utf-8-sig`, which accepts UTF-8 files with or without a BOM.
Specify the encoding explicitly for other files:

```bash
csv-preflight path/to/students.csv --encoding cp1251 --required name
python manage.py csv_preflight path/to/students.csv --encoding cp1251 --required name
```

Unknown or unsupported text encodings produce an error with exit code `2`.
The tool does not guess the encoding or change the file.

### Take the rules from a model

Add `--model` to use the rules you already wrote in a Django model:

```bash
python manage.py csv_preflight path/to/students.csv --model school.Student
```

```text
Line 3: Required value is blank: name
Line 4: Invalid value in grade: “ninth” value must be an integer.
Line 5: Duplicate value in student_id (first seen on line 2)
Line 5: Invalid value in language: Value 'xx' is not a valid choice.
```

Each column is checked against the field with the same name: its type, maximum length, choices, validators, and `unique=True`. A column can be left out if its field allows blanks or has a default. Use `--required` and `--unique` for anything the model does not cover.

Foreign keys, rules across several fields, and columns that match no field are not checked. The command itself does not query the database. Django writes the "Invalid value" messages and some of them repeat the value from the file, so treat the output like the data itself.

## What gets checked

| Check | Behavior |
| --- | --- |
| Headers | Reports duplicate headers and missing columns referenced by your rules. |
| Required values | `--required name` rejects blank or whitespace-only names. |
| Unique values | `--unique student_id` reports duplicates within the file. It skips blanks, so use `--required student_id` if blanks should fail too. |
| Row shape | Reports rows with too few or too many fields. |

Repeat `--required` and `--unique` to check more than one column. Values are trimmed before comparison, and matching is case-sensitive.

**Exit codes:** `0` valid · `1` validation issues · `2` file, encoding, or command-line error.

## Contributing

Run the tests with `python3 -m unittest discover -s tests -v`. For bug reports, please include a small synthetic CSV, the command you ran, and the output you expected. Do not share real student or customer records.

[Open an issue](https://github.com/ramazon07-cmd/django-csv-preflight/issues/new) · [Read the license](LICENSE)
