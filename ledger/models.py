import uuid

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


class RequestStatus(models.TextChoices):
    SUBMITTED = "submitted"
    IN_REVIEW = "in_review"
    READY = "ready_for_vp"
    CORRECTION = "needs_correction"
    APPROVED = "approved"
    REJECTED = "rejected"


class Request(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    status = models.CharField(
        max_length=20, choices=RequestStatus, default=RequestStatus.SUBMITTED
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=RequestStatus.values), name="request_status"
            ),
            models.UniqueConstraint(fields=["id", "owner"], name="request_id_owner"),
        ]


class Revision(models.Model):
    request = models.ForeignKey(Request, models.PROTECT, related_name="revisions")
    # Bound to request.owner by a composite FK so retries are unique per member.
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    submission_key = models.UUIDField()
    number = models.PositiveIntegerField()
    event = models.ForeignKey(EventBudget, models.PROTECT)
    purpose = models.CharField(max_length=500)
    contact = models.EmailField()
    requested_cents = CentsField()
    submitted_at = models.DateTimeField(default=timezone.now)
    image_count = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "submission_key"], name="member_submission"
            ),
            models.UniqueConstraint(fields=["request", "number"], name="revision_number"),
            models.CheckConstraint(
                condition=Q(number__gt=0, image_count__gt=0), name="revision_counts"
            ),
            models.CheckConstraint(condition=Q(requested_cents__gt=0), name="request_positive"),
            models.CheckConstraint(
                condition=Q(purpose__regex=r"\S", contact__regex=r"\S"),
                name="submission_details",
            ),
        ]


class ReceiptFile(models.Model):
    """Private object reference. Reuse within a purchase without copying the file."""

    request = models.ForeignKey(Request, models.PROTECT)
    storage_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)


class ReceiptImage(models.Model):
    revision = models.ForeignKey(Revision, models.PROTECT, related_name="images")
    file = models.ForeignKey(ReceiptFile, models.PROTECT)
    position = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [
            models.CheckConstraint(condition=Q(position__gt=0), name="image_position_positive"),
            models.UniqueConstraint(fields=["revision", "position"], name="image_order"),
            models.UniqueConstraint(fields=["revision", "file"], name="image_once"),
        ]


class AuditAction(models.TextChoices):
    SUBMIT = "submit"
    CORRECT = "correct"
    STATUS = "status"
    GRANT = "grant"
    REVOKE = "revoke"
    CATALOG = "catalog"


class AuditEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    occurred_at = models.DateTimeField(default=timezone.now)
    action = models.CharField(max_length=20, choices=AuditAction)
    request = models.ForeignKey(Request, models.PROTECT, null=True, blank=True)
    target_type = models.CharField(max_length=40)
    target_id = models.PositiveBigIntegerField()
    reason = models.TextField(blank=True)
    old_values = models.JSONField(default=dict)
    new_values = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(action__in=AuditAction.values), name="audit_action"
            ),
            models.CheckConstraint(
                condition=Q(target_id__gt=0, target_type__regex=r"\S"), name="audit_target"
            ),
            models.CheckConstraint(
                condition=Q(request__isnull=False)
                | Q(action__in=[AuditAction.GRANT, AuditAction.REVOKE, AuditAction.CATALOG]),
                name="audit_request_required",
            ),
        ]


class AccessLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    occurred_at = models.DateTimeField(default=timezone.now)
    allowed = models.BooleanField()
    request = models.ForeignKey(Request, models.PROTECT, null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(allowed=True, request__isnull=False)
                | Q(allowed=False, request__isnull=True),
                name="no_denied_request_id",
            ),
        ]
