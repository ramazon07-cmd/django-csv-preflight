"""Read CSV rules from a Django model. Only the Django command imports this module."""
from functools import partial

from django.core.exceptions import ValidationError
from django.db.models import NOT_PROVIDED


def rules_from_model(model):
    """Return ``validate`` arguments for the model's columns.

    Relations are skipped because checking them would query the database.
    """
    fields = [field for field in model._meta.concrete_fields if not field.is_relation]
    return {
        "required": [field.name for field in fields if _is_required(field)],
        "unique_if_present": [field.name for field in fields if field.unique],
        "checks": {field.name: partial(_find_errors, field) for field in fields},
        "normalize": {field.name: partial(_normalize, field) for field in fields if field.unique},
    }


def _is_required(field):
    has_db_default = getattr(field, "db_default", NOT_PROVIDED) is not NOT_PROVIDED  # Django 5.0+
    return field.editable and not (field.blank or field.has_default() or has_db_default)


def _normalize(field, value):
    try:
        key = field.to_python(value)
        hash(key)  # A list, such as from ArrayField, cannot be a dictionary key.
    except (ValidationError, TypeError, ValueError):
        return value  # Compare the text; the check for this column reports bad values.
    return key


def _find_errors(field, value):
    try:
        field.clean(value, None)
    except ValidationError as exc:
        return exc.messages
    except (TypeError, ValueError) as exc:  # ArrayField raises these for bad text.
        return [str(exc)]
    return []
