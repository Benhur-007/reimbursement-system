from django import template

from ledger.member import dollars

register = template.Library()


@register.filter
def cad(value):
    if value is None:
        return "—"
    return ("-" if value < 0 else "") + "$" + dollars(abs(value))
