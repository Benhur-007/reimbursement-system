"""Ephemeral receipt drafts. Provider data has no route to a financial write."""

from datetime import date
from time import monotonic

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.module_loading import import_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from accounts.delivery import FinanceDelivery

from .finance import original
from .finance_forms import Verification
from .member import dollars
from .models import AccessLog, AnalysisAttempt, Category, RequestStatus, Revision
from .recognition import Recognition
from .storage import read_verified

FIELDS = ("merchant", "date", "subtotal", "tax", "total", "category")


def validate_draft(raw, requested):
    if not isinstance(raw, dict) or raw.keys() - set(FIELDS):
        raise ValueError
    form = Verification(None)
    values = {}
    warnings = []
    for key, value in raw.items():
        if value is None:
            continue
        if not isinstance(value, str) or len(value) > 150 or not value.isprintable():
            raise ValueError
        try:
            if key == "date" and date.fromisoformat(value).isoformat() != value:
                raise ValueError
            values[key] = form.fields[key].clean(value)
        except ValidationError, ValueError:
            warnings.append(f"Check the {key} manually.")
    if not values:
        return {
            "error": "No usable details found. Enter them manually or request a clearer image."
        }
    if "total" in values:
        if values["total"] != requested:
            warnings.append("Receipt total differs from the requested amount.")
        if (
            "subtotal" in values
            and "tax" in values
            and values["subtotal"] + values["tax"] != values["total"]
        ):
            warnings.append("Subtotal plus tax differs from the receipt total.")
    for key in ("subtotal", "tax", "total"):
        if key in values:
            values[key] = dollars(values[key])
    return {"fields": {k: str(v) for k, v in values.items()}, "warnings": warnings}


def current(pk, actor, record):
    if pk > 2**63 - 1:
        return None
    row = (
        Revision.objects.filter(request_id=pk)
        .select_related("request")
        .order_by("-number")
        .first()
    )
    if (
        row
        and row.owner_id != actor.pk
        and row.request.status in (RequestStatus.SUBMITTED, RequestStatus.IN_REVIEW)
        and record
        == dict(
            purchase=pk,
            rev=row.pk,
            status=row.request.status,
            review=row.review_set.order_by("-reviewed_at", "-pk")
            .values_list("pk", flat=True)
            .first(),
        )
    ):
        return row
    return None


@never_cache
@login_required
@require_POST
def suggest(request, pk):
    delivery = FinanceDelivery(request)
    record = original(request).get("record")
    row = current(pk, request.user, record)
    if not row or not settings.RECEIPT_PROVIDER:
        AccessLog.objects.create(actor=request.user, allowed=False)
        return JsonResponse({}, status=404)
    images = list(row.images.select_related("file"))
    for image in images:
        AccessLog.objects.create(
            actor=request.user, allowed=True, request_id=pk, receipt=image.file
        )
    attempt = AnalysisAttempt(
        actor=request.user,
        revision=row,
        image_ids=[i.pk for i in images],
        provider=settings.RECEIPT_PROVIDER.rsplit(".", 1)[-1],
        model=settings.RECEIPT_MODEL,
        started_at=timezone.now(),
        images_sent=0,
        outcome="unavailable",
    )
    start = monotonic()
    result = {"error": "AI is unavailable. Continue manually or try again later."}
    try:
        provider = import_string(settings.RECEIPT_PROVIDER)
        data = [read_verified(i.file) for i in images]
        categories = dict(Category.objects.filter(active=True).values_list("pk", "name"))
        attempt.images_sent = len(data)
        raw = provider(data, categories, settings.RECEIPT_MODEL)
        draft = raw if isinstance(raw, Recognition) else Recognition(raw, ())
        result = validate_draft(draft.fields, row.requested_cents)
        for index in draft.unreadable:
            if type(index) is not int or not 0 <= index < len(images):
                raise ValueError
            warning = f"Image {images[index].position} yielded no usable details. Inspect it manually."
            if "error" in result:
                result["error"] += " " + warning
            else:
                result["warnings"].append(warning)
        attempt.outcome = "unreadable" if "error" in result else "extracted"
    except TimeoutError:
        attempt.outcome = "timeout"
        result = {"error": "AI timed out. Continue manually or try again."}
    except ValueError:
        attempt.outcome = "invalid"
        result = {"error": "AI returned unusable data. Check the receipt manually."}
    except OSError, ImportError, RuntimeError:
        pass
    attempt.duration_ms = round((monotonic() - start) * 1000)
    try:
        with transaction.atomic():
            status = 200
            if not delivery.valid():
                attempt.outcome, status = "discarded_auth", 403
            elif not current(pk, request.user, record):
                attempt.outcome, status = "discarded_revision", 409
            elif attempt.outcome == "extracted":
                attempt.outcome = "delivered"
            # A single append records the final decision. Never return fields if it fails.
            attempt.save(force_insert=True)
            return JsonResponse(result if status == 200 else {}, status=status)
    except DatabaseError:
        return JsonResponse({}, status=503)
