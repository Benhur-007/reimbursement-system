from django.shortcuts import render

from ledger.models import Role

from .access import FINANCE


def portal(request, template, title, *, status=200, **context):
    """Navigation uses the same grant snapshot as the view. Each view authorizes its own data."""
    grants = request.delivery.allowed_roles
    return render(
        request,
        template,
        {
            "title": title,
            "current": request.resolver_match.url_name,
            "finance": bool(grants & FINANCE),
            "vp": Role.VP in grants,
            "administrator": Role.ADMIN in grants,
            **context,
        },
        status=status,
    )
