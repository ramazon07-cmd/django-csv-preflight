from django.core.management.base import BaseCommand, CommandError

from csvpreflight.cli import add_arguments, check


class Command(BaseCommand):
    help = "Check a CSV without importing it or writing to the database."
    requires_system_checks = []

    def add_arguments(self, parser):
        add_arguments(parser)

    def handle(self, *args, **options):
        try:
            issues = check(options["path"], options["required"], options["unique"])
        except (OSError, UnicodeError) as exc:
            raise CommandError(f"Could not read CSV: {exc}", returncode=2) from exc
        for issue in issues:
            self.stderr.write(str(issue))
        if issues:
            raise CommandError(f"{len(issues)} issue(s) found.")
        self.stdout.write("CSV passed.")
