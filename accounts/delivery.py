"""Keep a private response bound to the login and grants that started it."""

from functools import wraps

from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY, load_backend
from django.contrib.auth.decorators import login_required
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, connection, transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from .access import FINANCE, active_grants


def grants(actor, roles):
    return {
        (pk, role): expiry
        for pk, role, expiry in active_grants()
        .filter(account=actor, role__in=roles)
        .values_list("pk", "role", "expires_at")
    }


def login_expiry(key, actor, backend):
    # Lock only for the final delivery decision. Sign-out deletes this DB row.
    session = Session.objects.select_for_update().filter(session_key=key).first()
    if not session or session.expire_date <= timezone.now():
        return None
    data = session.get_decoded()
    if data.get(SESSION_KEY) != str(actor.pk) or data.get(BACKEND_SESSION_KEY) != backend:
        return None
    fresh = load_backend(backend).get_user(actor.pk)
    if (
        fresh
        and fresh.is_active
        and constant_time_compare(data.get(HASH_SESSION_KEY, ""), actor.get_session_auth_hash())
        and constant_time_compare(data.get(HASH_SESSION_KEY, ""), fresh.get_session_auth_hash())
    ):
        return session.expire_date
    return None


class Delivery:
    scope = {"admin", *FINANCE}

    def __init__(self, request):
        self.actor = request.user
        self.grants = grants(self.actor, self.scope)
        # Only the starting grants can authorize reads, writes or navigation.
        # A later grant can disappear again before valid() runs.
        self.allowed_roles = frozenset(role for _, role in self.grants)
        self.session_key = request.session.session_key
        self.backend = request.session[BACKEND_SESSION_KEY]

    def valid(self, *, writing=False):
        """Call inside the final transaction, after slow work has finished."""
        # Serialize with change_access (ledger 0009) and session deletion.
        with connection.cursor() as cursor:
            if writing:
                # Finance SQL may hold a grant row that change_access needs.
                # Never wait on its advisory lock in reverse order.
                cursor.execute("SELECT pg_try_advisory_xact_lock_shared(362, 2)")
                if not cursor.fetchone()[0]:
                    return False
            else:
                cursor.execute("SELECT pg_advisory_xact_lock_shared(362, 2)")
        expiry = login_expiry(self.session_key, self.actor, self.backend)
        if not expiry or grants(self.actor, self.scope) != self.grants:
            return False
        # Even the final grant query can wait. Its filter timestamp predates that wait.
        now = timezone.now()
        return expiry > now and all(end is None or end > now for end in self.grants.values())

    def check_write(self):
        if not self.valid(writing=True):
            raise PermissionDenied


class FinanceDelivery(Delivery):
    scope = FINANCE

    def __init__(self, request):
        super().__init__(request)
        if not self.grants:
            raise PermissionDenied


def private_view(view):
    @login_required
    @wraps(view)
    def checked(request, *args, **kwargs):
        request.delivery = Delivery(request)
        response = view(request, *args, **kwargs)
        # Successful writes already checked inside their transaction.
        if not response.has_header("Location"):
            try:
                with transaction.atomic():
                    if not request.delivery.valid():
                        raise PermissionDenied
            except DatabaseError:
                return HttpResponse(
                    "Access check unavailable. Check your records before retrying.", status=503
                )
        return response

    return checked
