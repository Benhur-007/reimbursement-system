from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone

from .fields import CentsField


class Role(models.TextChoices):
    ADMIN = "admin", "Administrator"
    FINANCE = "finance", "Finance reviewer"
    VP = "vp", "Finance VP"


class RoleGrant(models.Model):
    account = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name="grants")
    role = models.CharField(max_length=12, choices=Role)
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name="+")
    granted_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name="+", null=True, blank=True
    )
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(role__in=Role.values), name="known_role"),
            models.CheckConstraint(condition=~Q(account=F("granted_by")), name="no_self_grant"),
            models.CheckConstraint(
                condition=Q(expires_at__isnull=True) | Q(expires_at__gt=F("granted_at")),
                name="grant_expiry_after_start",
            ),
            models.CheckConstraint(
                condition=Q(revoked_at__isnull=True, revoked_by__isnull=True)
                | Q(
                    revoked_at__isnull=False,
                    revoked_by__isnull=False,
                    revoked_at__gte=F("granted_at"),
                ),
                name="grant_revocation_actor_and_time",
            ),
            models.UniqueConstraint(
                fields=["account", "role"],
                condition=Q(expires_at=None, revoked_at=None),
                name="one_indefinite_role",
            ),
        ]


class FundingSource(models.Model):
    name = models.CharField(max_length=100)
    term = models.CharField(max_length=20)
    opening_cents = CentsField()
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(name__regex=r"\S", term__regex=r"\S"), name="fund_named"
            ),
            models.UniqueConstraint(Lower("name"), "term", name="fund_per_term"),
            # Referenced by the composite foreign key on event budgets.
            models.UniqueConstraint(fields=["id", "term"], name="fund_id_term"),
        ]


class EventBudget(models.Model):
    name = models.CharField(max_length=100)
    term = models.CharField(max_length=20)
    limit_cents = CentsField()
    default_fund = models.ForeignKey(FundingSource, models.PROTECT)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(name__regex=r"\S", term__regex=r"\S"), name="event_named"
            ),
            models.UniqueConstraint(Lower("name"), "term", name="event_per_term"),
        ]


class Category(models.Model):
    name = models.CharField(max_length=100)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(name__regex=r"\S"), name="category_named"),
            models.UniqueConstraint(Lower("name"), name="category_unique_name"),
        ]
