"""Read current authority from PostgreSQL. Never cache roles in the session."""

from django.core.exceptions import PermissionDenied
from django.db import connection
from django.db.models import Q
from django.utils import timezone

from ledger.models import Request, Role, RoleGrant

FINANCE = {Role.FINANCE, Role.VP}


def active_grants():
    now = timezone.now()
    return RoleGrant.objects.filter(
        account__is_active=True, granted_at__lte=now, revoked_at=None
    ).filter(Q(expires_at=None) | Q(expires_at__gt=now))


def roles(user):
    if not user.is_authenticated or not user.is_active:
        return set()
    return set(active_grants().filter(account=user).values_list("role", flat=True))


def visible_requests(delivery):
    user = delivery.actor
    if not user.is_authenticated or not user.is_active:
        return Request.objects.none()
    if delivery.allowed_roles & FINANCE:
        return Request.objects.all()
    return Request.objects.filter(owner=user, owner__is_active=True)


def can_review(user, purchase):
    return purchase.owner_id != user.pk and bool(roles(user) & FINANCE)


def can_decide(user, purchase):
    return purchase.owner_id != user.pk and Role.VP in roles(user)


def change_role(actor, *, reason, account=None, role=None, expires_at=None, revoke_id=None):
    if Role.ADMIN not in roles(actor):
        raise PermissionDenied
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT public.change_access(%s,%s,%s,%s,%s,%s)",
            [actor.pk, account.pk if account else None, role, expires_at, revoke_id, reason],
        )
        if not cursor.fetchone()[0]:
            raise PermissionDenied
