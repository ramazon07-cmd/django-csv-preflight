# Django CSV Preflight

Catch bad CSV rows before importing them. Report missing headers, blank required
values, duplicate IDs, and malformed rows with their line numbers. This tool
only reads files; it does not import data or write to a database.

## Try it without Django (Python 3.10+)

```bash
python3 -m csvpreflight.cli examples/students.csv --required name --unique student_id
```

```text
Line 3: Required value is blank: name
Line 4: Duplicate value in student_id (first seen on line 2)
```

Use `examples/valid.csv` in the same command for a passing example.
Repeat `--required` or `--unique` for additional columns. Matching trims leading
and trailing whitespace and is case-sensitive. Empty values are ignored by
`--unique`; also use `--required` to reject them. The exit codes are 0 (valid),
1 (validation issues), and 2 (file/encoding or command-line error).

## Install in a Django project

From your Django project's active virtual environment, use the absolute path
to this unpacked folder (the archive is not published to PyPI):

```bash
python -m pip install '/absolute/path/to/django-csv-preflight[django]'
```

Add `"csvpreflight"` to your project's `INSTALLED_APPS`, then run:

```bash
python manage.py csv_preflight students.csv --required name --unique student_id
```

No models or migrations are needed. Use synthetic CSVs in public issues.
The tool checks file content only, not uniqueness against your database.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT.
