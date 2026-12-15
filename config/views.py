from django.conf import settings
from django.db import DatabaseError, connection
from django.http import FileResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


@require_safe
@never_cache
def home(request):
    """Check connectivity on demand without reading any user data."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            connected = cursor.fetchone() == (1,)
    except DatabaseError:
        connected = False
    return render(
        request, "home.html", {"connected": connected}, status=200 if connected else 503
    )


@require_safe
def asset(request, filename):
    """Local development with DEBUG off. Only fixed names from the URLconf."""
    return FileResponse((settings.BASE_DIR / "static" / filename).open("rb"))
