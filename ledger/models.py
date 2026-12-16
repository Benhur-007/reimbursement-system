import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone

from .fields import CentsField, SignedCentsField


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

    request = models.ForeignKey(Request, models.PROTECT, null=True, blank=True)
    staged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, null=True, blank=True
    )
    digest = models.CharField(max_length=64, blank=True)
    image_format = models.CharField(max_length=4, blank=True)
    storage_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(request__isnull=False, staged_by=None)
                | Q(
                    request=None,
                    staged_by__isnull=False,
                    digest__regex="^[0-9a-f]{64}$",
                    image_format__in=["JPEG", "PNG"],
                ),
                name="receipt_request_or_private_stage",
            )
        ]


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
    receipt = models.ForeignKey(ReceiptFile, models.PROTECT, null=True, blank=True)
    request = models.ForeignKey(Request, models.PROTECT, null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(allowed=True, request__isnull=False)
                | Q(allowed=True, receipt__isnull=False)
                | Q(allowed=False, request__isnull=True, receipt__isnull=True),
                name="no_denied_request_id",
            ),
        ]


class Review(models.Model):
    revision = models.ForeignKey(Revision, models.PROTECT)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    reviewed_at = models.DateTimeField(default=timezone.now)
    category = models.ForeignKey(Category, models.PROTECT, null=True, blank=True)
    merchant = models.CharField(max_length=150, blank=True)
    purchased_on = models.DateField(null=True, blank=True)
    verified_cents = CentsField(null=True, blank=True)
    subtotal_cents = CentsField(null=True, blank=True)
    tax_cents = CentsField(null=True, blank=True)
    private_note = models.TextField(blank=True)
    member_message = models.TextField(blank=True)
    returned = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(returned=True)
                | Q(
                    merchant__regex=r"\S",
                    category__isnull=False,
                    purchased_on__isnull=False,
                    verified_cents__isnull=False,
                    verified_cents__gt=0,
                ),
                name="verified_details",
            ),
            models.CheckConstraint(
                condition=Q(returned=False) | Q(member_message__regex=r"\S"),
                name="return_message",
            ),
        ]


class ReviewFlag(models.Model):
    revision = models.ForeignKey(Revision, models.PROTECT)
    kind = models.CharField(max_length=60)
    source = models.CharField(max_length=10)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, null=True, blank=True
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(source__in=["rule", "ai"], kind__regex=r"\S"), name="flag_source"
            ),
            models.CheckConstraint(
                condition=Q(resolved_by=None, resolved_at=None, resolution="")
                | Q(
                    resolved_by__isnull=False,
                    resolved_at__isnull=False,
                    resolution__regex=r"\S",
                ),
                name="flag_resolution",
            ),
        ]


class Outcome(models.TextChoices):
    APPROVE = "approve"
    REJECT = "reject"
    RETURN = "return"


class Decision(models.Model):
    review = models.OneToOneField(Review, models.PROTECT)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    decided_at = models.DateTimeField(default=timezone.now)
    outcome = models.CharField(max_length=10, choices=Outcome)
    reason = models.TextField(blank=True)
    # Snapshots may already be negative after a justified overrun.
    event_available_cents = SignedCentsField(null=True, blank=True)
    fund_available_cents = SignedCentsField(null=True, blank=True)
    overrun_reason = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    outcome=Outcome.APPROVE,
                    event_available_cents__isnull=False,
                    fund_available_cents__isnull=False,
                )
                | Q(outcome__in=[Outcome.REJECT, Outcome.RETURN], reason__regex=r"\S"),
                name="decision_details",
            ),
        ]


class ApprovedExpense(models.Model):
    request = models.OneToOneField(Request, models.PROTECT)
    decision = models.OneToOneField(Decision, models.PROTECT)
    fund = models.ForeignKey(FundingSource, models.PROTECT)
    approved_cents = CentsField()
    approved_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(approved_cents__gt=0), name="approval_positive"),
        ]


class PaymentStatus(models.TextChoices):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    RECEIVED = "cheque_received"
    HELD = "on_hold"
    CANCELLED = "cancelled"
    CLOSED = "closed"


class Method(models.TextChoices):
    CHEQUE = "cheque"
    TRANSFER = "e_transfer"
    OTHER = "other"


class PaymentGroup(models.Model):
    payee = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    method = models.CharField(max_length=12, choices=Method)
    other_method = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=PaymentStatus, default=PaymentStatus.DRAFT)
    created_at = models.DateTimeField(default=timezone.now)
    requisition_number = models.CharField(max_length=50, null=True, blank=True)
    external_reference = models.CharField(max_length=100, blank=True)
    confirmed_total_cents = CentsField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=PaymentStatus.values), name="payment_status"
            ),
            models.CheckConstraint(
                condition=Q(method=Method.OTHER, other_method__regex=r"\S")
                | Q(method__in=[Method.CHEQUE, Method.TRANSFER], other_method=""),
                name="payment_method",
            ),
            models.CheckConstraint(
                condition=Q(method=Method.CHEQUE)
                | (Q(requisition_number=None) & ~Q(status=PaymentStatus.RECEIVED)),
                name="cheque_only",
            ),
            models.CheckConstraint(
                condition=Q(
                    requisition_number__isnull=False, requisition_number__regex=r"^\S+$"
                )
                | (
                    Q(requisition_number=None)
                    & (
                        ~Q(method=Method.CHEQUE)
                        | Q(status__in=[PaymentStatus.DRAFT, PaymentStatus.CANCELLED])
                    )
                ),
                name="cheque_reference",
            ),
            models.UniqueConstraint(Lower("requisition_number"), name="unique_requisition"),
            models.CheckConstraint(
                condition=Q(
                    status=PaymentStatus.CLOSED,
                    confirmed_total_cents__isnull=False,
                    completed_at__isnull=False,
                )
                | (~Q(status=PaymentStatus.CLOSED) & Q(completed_at=None)),
                name="payment_completion",
            ),
        ]


class GroupItem(models.Model):
    group = models.ForeignKey(PaymentGroup, models.PROTECT, related_name="items")
    expense = models.ForeignKey(ApprovedExpense, models.PROTECT)
    released_at = models.DateTimeField(null=True, blank=True)
    actual_cents = CentsField(null=True, blank=True)
    shortfall_reason = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["expense"], condition=Q(released_at=None), name="one_unreleased_expense"
            ),
            models.UniqueConstraint(fields=["group", "expense"], name="one_item_per_group"),
        ]


class PaymentEvent(models.Model):
    group = models.ForeignKey(PaymentGroup, models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    occurred_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=20, choices=PaymentStatus)
    evidence_reference = models.CharField(max_length=150, blank=True)
    reason = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["group"],
                condition=Q(status=PaymentStatus.CLOSED),
                name="one_closure_per_group",
            ),
            models.CheckConstraint(
                condition=Q(status__in=PaymentStatus.values), name="event_payment_status"
            ),
            models.CheckConstraint(
                condition=~Q(status=PaymentStatus.CLOSED) | Q(evidence_reference__regex=r"\S"),
                name="closure_evidence",
            ),
        ]


class AnalysisAttempt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    revision = models.ForeignKey(Revision, models.PROTECT)
    image_ids = models.JSONField()
    provider = models.CharField(max_length=40)
    model = models.CharField(max_length=40)
    started_at = models.DateTimeField()
    duration_ms = models.PositiveIntegerField()
    outcome = models.CharField(max_length=20)
    images_sent = models.PositiveSmallIntegerField()
