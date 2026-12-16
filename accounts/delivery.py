"""Keep a pending Finance response bound to the login and grants that started it."""

from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY, load_backend
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from .access import FINANCE, active_grants


def finance_grants(actor):
    return set(
        active_grants().filter(account=actor, role__in=FINANCE).values_list("pk", "role")
    )


def same_login(key, actor, backend):
    # Lock only for the final delivery decision. Sign-out deletes this DB row.
    session = Session.objects.select_for_update().filter(session_key=key).first()
    if not session or session.expire_date <= timezone.now():
        return False
    data = session.get_decoded()
    if data.get(SESSION_KEY) != str(actor.pk) or data.get(BACKEND_SESSION_KEY) != backend:
        return False
    fresh = load_backend(backend).get_user(actor.pk)
    return bool(
        fresh
        and fresh.is_active
        and constant_time_compare(data.get(HASH_SESSION_KEY, ""), actor.get_session_auth_hash())
        and constant_time_compare(data.get(HASH_SESSION_KEY, ""), fresh.get_session_auth_hash())
    )


class FinanceDelivery:
    def __init__(self, request):
        self.actor = request.user
        self.grants = finance_grants(self.actor)
        if not self.grants:
            raise PermissionDenied
        self.session_key = request.session.session_key
        self.backend = request.session[BACKEND_SESSION_KEY]

    def valid(self):
        """Call inside the final transaction, after slow work has finished."""
        # Serialize with change_access (ledger 0009) and session deletion.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock_shared(362, 2)")
        return (
            same_login(self.session_key, self.actor, self.backend)
            and finance_grants(self.actor) == self.grants
        )
