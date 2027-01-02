# Django CSV Preflight

**Catch bad CSV rows before they reach your database.**

Django CSV Preflight checks a CSV before you import it. It reports missing or duplicate headers, blank required values, duplicate IDs, and rows with the wrong number of fields. Each row-level issue points back to its physical line in the file. In a Django project it can also take the rules from your model.

**Python 3.10+ · No dependencies for the standalone CLI · [MIT license](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/LICENSE)**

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

Try [examples/valid.csv](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/examples/valid.csv) with the same flags for a passing run.

## Example files

| File | Command | Output |
| --- | --- | --- |
| [students.csv](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/examples/students.csv) | `python3 -m csvpreflight.cli examples/students.csv --required name --unique student_id` | `Line 3: Required value is blank: name`<br>`Line 4: Duplicate value in student_id (first seen on line 2)` |
| [valid.csv](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/examples/valid.csv) | `python3 -m csvpreflight.cli examples/valid.csv --required name --unique student_id` | `CSV passed.` |
| [duplicate_headers.csv](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/examples/duplicate_headers.csv) | `python3 -m csvpreflight.cli examples/duplicate_headers.csv` | `Line 1: Duplicate column name: id` |
| [blank_column_name.csv](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/examples/blank_column_name.csv) | `python3 -m csvpreflight.cli examples/blank_column_name.csv` | `Line 1: Blank column name` |
| [row_field_counts.csv](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/examples/row_field_counts.csv) | `python3 -m csvpreflight.cli examples/row_field_counts.csv` | `Line 2: Expected 2 cells; got 1`<br>`Line 3: Expected 2 cells; got 3` |
| [unclosed_quote.csv](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/examples/unclosed_quote.csv) | `python3 -m csvpreflight.cli examples/unclosed_quote.csv` | `Line 2: Invalid CSV: unexpected end of data` |

Use `-` to read from standard input instead of a file:

```bash
cat examples/students.csv | python3 -m csvpreflight.cli - --required name --unique student_id
```

## Install

In your project's virtual environment:

```bash
python -m pip install django-csv-preflight
csv-preflight path/to/students.csv --required name --unique student_id
```

### Use it with Django

```bash
python -m pip install "django-csv-preflight[django]"
```

Add `"csvpreflight"` to `INSTALLED_APPS`, then run:

```bash
python manage.py csv_preflight path/to/students.csv --required name --unique student_id
```

No models or migrations are needed. The command reads the file and reports issues; it does not import rows or check them against existing database records.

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

Each column is checked against the field with the same name: its type, maximum length, choices, validators, and `unique=True`. A column can be left out if its field allows blanks or has a default. Use `--required`, `--unique`, `--unique-together` and `--pattern` for anything the model does not cover.

Foreign keys, rules across several fields, and columns that match no field are not checked. The command itself does not query the database. Django writes the "Invalid value" messages and some of them repeat the value from the file, so treat the output like the data itself.

## What gets checked

| Check | Behavior |
| --- | --- |
| Headers | Reports duplicate headers and missing columns referenced by your rules. |
| Required values | `--required name` rejects blank or whitespace-only names. |
| Unique values | `--unique student_id` reports duplicates within the file. It skips blanks, so use `--required student_id` if blanks should fail too. |
| Unique together | `--unique-together student_id date` reports rows that repeat both values. It skips a row if one of them is blank. |
| Patterns | `--pattern student_id "S\d{2}"` reports values that do not match the pattern. It skips blanks. |
| Row shape | Reports rows with too few or too many fields. |

Repeat `--required` and `--unique` to check more than one column. Values are trimmed before comparison, and matching is case-sensitive.

**Exit codes:** `0` valid · `1` validation issues · `2` file, encoding, or command-line error.

### Check columns together

`--unique` looks at one column at a time. Use `--unique-together` when only the combination has to be unique. In [examples/marks.csv](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/examples/marks.csv) a student can have many marks, but only one per day:

```bash
python3 -m csvpreflight.cli examples/marks.csv --unique-together student_id date
```

```text
Line 5: Duplicate values in student_id, date (first seen on line 2)
```

Put the file before the option, otherwise it counts as another column. Repeat the option to check more than one group.

### Check values against a pattern

`--pattern` takes a column and a [regular expression](https://docs.python.org/3/library/re.html#regular-expression-syntax). In [examples/ids.csv](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/examples/ids.csv) the second ID should be `S02`:

```bash
python3 -m csvpreflight.cli examples/ids.csv --pattern student_id "S\d{2}"
```

```text
Line 3: Value does not match the pattern: student_id
```

The whole value has to match, so `S013` would be reported too. Repeat the option to check more columns. Two patterns for the same column both have to match. Write `[-]` for a `-` at the start of a pattern, because older Python versions take it for an option.

## Contributing

Run the tests with `python3 -m unittest discover -s tests -v`. For bug reports, please include a small synthetic CSV, the command you ran, and the output you expected. Do not share real student or customer records.

[Open an issue](https://github.com/ramazon07-cmd/django-csv-preflight/issues/new) · [Read the license](https://github.com/ramazon07-cmd/django-csv-preflight/blob/main/LICENSE)
