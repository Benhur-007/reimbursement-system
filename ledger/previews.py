"""Static design examples. No ledger reads, IDs from the browser or action handlers."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from accounts.access import FINANCE, roles
from accounts.portal import portal

# URL name, heading and additional grant required.
SCREENS = {"payments": ("Payments & requisitions", FINANCE)}


@never_cache
@login_required
@require_safe
def preview(request):
    screen = request.resolver_match.url_name
    title, required = SCREENS[screen]
    if required and not required.intersection(roles(request.user)):
        raise PermissionDenied
    return portal(request, f"preview/{screen}.html", title, finance_preview=bool(required))
