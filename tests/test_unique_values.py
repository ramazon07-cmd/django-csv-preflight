import io
import json
import unittest
from importlib.util import find_spec

from csvpreflight.core import validate


def define_model():
    from django.db import models

    class ListField(models.Field):
        """Returns a list, the way the PostgreSQL ArrayField does."""

        def to_python(self, value):
            return json.loads(value)

    class UniqueValues(models.Model):
        number = models.IntegerField(unique=True)
        amount = models.DecimalField(max_digits=5, decimal_places=2, unique=True)
        code = models.CharField(max_length=10, unique=True)
        tags = ListField(unique=True, blank=True)

        class Meta:
            app_label = "csvpreflight"

    return UniqueValues


@unittest.skipUnless(find_spec("django"), "Django is not installed")
class UniqueValueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import django
        from django.conf import settings

        if not settings.configured:
            settings.configure(INSTALLED_APPS=["csvpreflight"])
            django.setup()
        cls.model = define_model()

    def messages(self, text):
        from csvpreflight.model_rules import rules_from_model

        rules = rules_from_model(self.model)
        return [issue.message for issue in validate(io.StringIO(text), **rules)]

    def check(self, column, first, second):
        rows = [{"number": "1", "amount": "1", "code": "a"},
                {"number": "2", "amount": "2", "code": "b"}]
        rows[0][column], rows[1][column] = first, second
        return self.messages("number,amount,code\n" + "".join(
            f"{row['number']},{row['amount']},{row['code']}\n" for row in rows))

    def test_integers_are_compared_as_numbers(self):
        self.assertEqual(self.check("number", "7", "007"),
                         ["Duplicate value in number (first seen on line 2)"])

    def test_decimals_are_compared_as_numbers(self):
        self.assertEqual(self.check("amount", "1.5", "1.50"),
                         ["Duplicate value in amount (first seen on line 2)"])

    def test_char_values_stay_different(self):
        self.assertEqual(self.check("code", "7", "007"), [])

    def test_list_values_are_compared_as_text(self):
        self.assertEqual(self.messages("number,amount,code,tags\n1,1,a,[1]\n2,2,b,[1]\n3,3,c,[2]\n"),
                         ["Duplicate value in tags (first seen on line 2)"])
