import io
import unittest

import django
from django.conf import settings

if not settings.configured:
    settings.configure(INSTALLED_APPS=["csvpreflight"])
    django.setup()

from django.db import models

from csvpreflight.core import validate
from csvpreflight.model_rules import rules_from_model


class UniqueValues(models.Model):
    number = models.IntegerField(unique=True)
    amount = models.DecimalField(max_digits=5, decimal_places=2, unique=True)
    code = models.CharField(max_length=10, unique=True)

    class Meta:
        app_label = "csvpreflight"


class UniqueValueTests(unittest.TestCase):
    def check(self, column, first, second):
        rows = [{"number": "1", "amount": "1", "code": "a"},
                {"number": "2", "amount": "2", "code": "b"}]
        rows[0][column], rows[1][column] = first, second
        data = io.StringIO("number,amount,code\n" + "".join(
            f"{row['number']},{row['amount']},{row['code']}\n" for row in rows))
        rules = rules_from_model(UniqueValues)
        return [issue.message for issue in validate(data, **rules)]

    def test_integers_are_compared_as_numbers(self):
        self.assertEqual(self.check("number", "7", "007"),
                         ["Duplicate value in number (first seen on line 2)"])

    def test_decimals_are_compared_as_numbers(self):
        self.assertEqual(self.check("amount", "1.5", "1.50"),
                         ["Duplicate value in amount (first seen on line 2)"])

    def test_char_values_stay_different(self):
        self.assertEqual(self.check("code", "7", "007"), [])
