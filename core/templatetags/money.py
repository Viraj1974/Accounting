from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def money(value, blank_zero=False):
    """1234.5 -> '1,234.50'; negatives shown as (1,234.50) the accounting way."""
    if value in (None, ""):
        return ""
    try:
        value = Decimal(value)
    except (InvalidOperation, TypeError):
        return value
    if blank_zero and value == 0:
        return ""
    text = f"{abs(value):,.2f}"
    return f"({text})" if value < 0 else text


@register.filter
def indent(depth):
    return f"{int(depth) * 1.25}rem"
