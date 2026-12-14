from django.db import DatabaseError, connection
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
