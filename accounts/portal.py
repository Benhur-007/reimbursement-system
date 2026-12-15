from django.shortcuts import render

from ledger.models import Role

from .access import FINANCE, roles


def portal(request, template, title, *, status=200, **context):
    """Navigation reflects current grants. Each view authorizes its own data."""
    grants = roles(request.user)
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
