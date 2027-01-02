from argparse import SUPPRESS

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError

from csvpreflight.cli import add_arguments, check, compile_pattern
from csvpreflight.model_rules import rules_from_model
from csvpreflight.output import format_result


def get_model(label):
    try:
        return apps.get_model(label)
    except (LookupError, ValueError) as exc:
        raise CommandError(f"Unknown model: {label}. Use app_label.ModelName.", returncode=2) from exc


class Command(BaseCommand):
    help = "Check a CSV without importing it or writing to the database."
    requires_system_checks = []

    def add_arguments(self, parser):
        add_arguments(parser)
        if parser.allow_abbrev:
            # These used to abbreviate Django's --force-color before --format was added.
            parser.add_argument("--f", "--fo", "--for", dest="force_color", action="store_true",
                                default=SUPPRESS, help=SUPPRESS)
        parser.add_argument("--model", metavar="APP.MODEL", help="Also use the rules of this model, like school.Student")

    def handle(self, *args, **options):
        rules = rules_from_model(get_model(options["model"])) if options["model"] else {}
        rules["required"] = [*options["required"], *rules.get("required", [])]
        rules["unique_together"] = options["unique_together"]
        try:  # call_command() does not send keyword arguments through the parser.
            rules["patterns"] = [compile_pattern(*pattern) for pattern in options["pattern"]]
        except ValueError as exc:
            raise CommandError(str(exc), returncode=2) from exc
        try:
            issues = check(options["path"], unique=options["unique"], **rules)
        except (OSError, UnicodeError) as exc:
            raise CommandError(f"Could not read CSV: {exc}", returncode=2) from exc
        if options["format"] == "json":
            self.stdout.write(format_result(issues, options["format"]))
            if issues:
                raise CommandError(f"{len(issues)} issue(s) found.")
            return
        for issue in issues:
            self.stderr.write(str(issue))
        if issues:
            raise CommandError(f"{len(issues)} issue(s) found.")
        self.stdout.write("CSV passed.")
