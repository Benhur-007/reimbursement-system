"""One member action per signed form. Finance transitions have no entry point here."""

import uuid

from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.db.models import Q

from .models import EventBudget, ReceiptFile, Revision
from .storage import TOTAL_LIMIT, evidence_transaction, read_verified


class Conflict(Exception):
    """The form, evidence or purchase is no longer current."""


class EventChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.name} · {obj.term}"


class PurchaseForm(forms.Form):
    event = EventChoice(
        queryset=EventBudget.objects.filter(active=True).order_by("-term", "name"),
        empty_label="Choose an event",
    )
    purpose = forms.CharField(
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "What did you buy and why?"}),
    )
    amount = forms.RegexField(
        regex=r"^[0-9]{1,17}(?:\.[0-9]{1,2})?\Z",
        label="Requested amount (CAD)",
        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0.00"}),
        error_messages={
            "invalid": "Enter dollars and up to two decimal places, such as 41.60."
        },
    )
    contact = forms.EmailField(label="Contact email", max_length=254)

    def clean_amount(self):
        dollars, _, fraction = self.cleaned_data["amount"].partition(".")
        cents = int(dollars) * 100 + int(fraction.ljust(2, "0"))
        if not 0 < cents <= 2**63 - 1:
            raise ValidationError("Enter a positive amount within the supported range.")
        return cents


def ticket(user, purchase_id, revision_id):
    return signing.dumps([user.pk, purchase_id, revision_id, uuid.uuid4().hex], salt="purchase")


def unpack(user, purchase_id, token):
    try:
        actor, target, expected, key = signing.loads(token, salt="purchase")
    except signing.BadSignature as exc:
        raise Conflict from exc
    if (actor, target) != (user.pk, purchase_id):
        raise Conflict
    return expected, uuid.UUID(key)


def available(user, previous):
    allowed = Q(staged_by=user, request=None)
    if previous:
        allowed |= Q(
            request_id=previous.request_id,
            request__owner=user,
            pk__in=previous.images.values("file_id"),
        )
    return ReceiptFile.objects.filter(allowed)


def submit(user, previous, key, data, selected, uploads, *, delivery=None):
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    if not 1 <= len(selected) + len(uploads) <= 5 or len(set(selected)) != len(selected):
        raise ValidationError("Choose 1–5 different images for this purchase.")
    if any(
        not s.isascii() or not s.isdigit() or len(s) > 19 or int(s) > 2**63 - 1
        for s in selected
    ):
        raise ValidationError("Choose images from your list.")
    ids = list(map(int, selected))
    with evidence_transaction(delivery) as store, connection.cursor() as cursor:
        # A simultaneous retry must see the winner before creating private files.
        cursor.execute("SELECT pg_advisory_xact_lock(%s::bigint)", [key.int >> 65])
        saved = Revision.objects.filter(owner=user, submission_key=key).first()
        if saved:
            return saved.request_id, False
        receipts = list(available(user, previous).filter(pk__in=ids))
        if len(receipts) != len(ids):
            raise ValidationError("An image is unavailable. Check your selection.")
        try:
            total = sum(len(read_verified(f)) for f in receipts)
        except OSError as exc:
            raise ValidationError(
                "We couldn’t verify one of the images. Replace it before submitting."
            ) from exc
        if uploads:
            if total + sum(f.size for f in uploads) > TOTAL_LIMIT:
                raise ValidationError("Choose images that total 15 MB or less.")
            new_ids = store(user, uploads)
            total += sum(
                len(read_verified(f)) for f in available(user, None).filter(pk__in=new_ids)
            )
            ids.extend(new_ids)
        if total > TOTAL_LIMIT:
            raise ValidationError("Choose images that total 15 MB or less.")
        cursor.execute(
            """SELECT public.submit_purchase(%s,%s,%s,%s,%s,%s,%s,%s,%s::bigint[])""",
            [
                user.pk,
                key,
                previous.request_id if previous else None,
                previous.pk if previous else None,
                data["event"].pk,
                data["purpose"],
                data["contact"],
                data["amount"],
                ids,
            ],
        )
        result = cursor.fetchone()[0]
        if not result:
            raise Conflict
        return result, True
