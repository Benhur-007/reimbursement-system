"""Static design examples. No ledger reads, IDs from the browser or action handlers."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from accounts.access import FINANCE, roles
from accounts.portal import portal

from .models import Role

# URL name, heading and additional grant required. Empty sets are member pages.
SCREENS = {
    "purchase": ("New purchase", set()),
    "tracking": ("Request details", set()),
    "correction": ("Correct a purchase", set()),
    "queue": ("Review queue", FINANCE),
    "verification": ("Verify a receipt", FINANCE),
    "decision": ("VP decision", {Role.VP}),
    "log": ("Internal Log", FINANCE),
    "payments": ("Payments & requisitions", FINANCE),
    "budgets": ("Budgets & funding", FINANCE),
}


@never_cache
@login_required
@require_safe
def preview(request):
    screen = request.resolver_match.url_name
    title, required = SCREENS[screen]
    if required and not required.intersection(roles(request.user)):
        raise PermissionDenied
    return portal(request, f"preview/{screen}.html", title, finance_preview=bool(required))
