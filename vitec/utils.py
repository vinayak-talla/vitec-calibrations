from .models import EVALUATION_TYPES, INSTRUMENT_TYPES, UNIT_TYPES, DropdownOption


def dropdown_context():
    """Every dropdown list the instrument templates use, keyed by template variable.

    The fixed lists come from code; the subtype lists (pipette_types, rpm_types, ...)
    come from DropdownOption in one query.
    """
    lists = {key: [] for key in DropdownOption.ListKey.values}
    for key, value in DropdownOption.objects.values_list("list_key", "value"):
        lists[key].append(value)
    return {
        "instrument_types": INSTRUMENT_TYPES,
        "unit_types": UNIT_TYPES,
        "evaluation_types": EVALUATION_TYPES,
        **lists,
    }
