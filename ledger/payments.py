"""External records only. The database is authoritative for eligibility and transitions."""

import json
from itertools import groupby

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, IntegrityError
from django.db.models import Max
from django.http import Http404
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from accounts.delivery import private_view
from accounts.portal import portal

from .finance import authorize, call, failure, original, sign
from .finance_forms import Money, note
from .models import ApprovedExpense, AuditEvent, Method, PaymentGroup
from .templatetags.finance import cad

STAGES = {
    "draft": "Draft",
    "submitted": "Submitted",
    "cheque_received": "Cheque received",
    "on_hold": "On hold",
    "closed": "Reconciled",
    "cancelled": "Cancelled",
}
LABELS = {
    "draft": "Create draft",
    "submit": "Record submission",
    "receive": "Record cheque receipt",
    "resume": "Resume existing submission",
    "cancel": "Cancel and release expenses",
    "hold": "Place on hold",
    "close": "Record final payment",
}


class Draft(forms.Form):
    method = forms.ChoiceField(
        choices=[("cheque", "Cheque"), ("e_transfer", "E-transfer"), ("other", "Other")]
    )
    other = forms.CharField(
        label="Describe other method (if selected)", max_length=100, required=False
    )

    def clean(self):
        data = super().clean()
        if bool(data.get("other")) != (data.get("method") == Method.OTHER):
            self.add_error("other", "Enter a description only for Other.")
        return data


def transitions(group, received):
    if group.status == "draft":
        return ["submit", "cancel"]
    if group.status == "on_hold":
        return (
            ["resume"]
            + (["receive"] if group.method == "cheque" and not received else [])
            + ["close", "cancel"]
        )
    if group.status == "submitted" and group.method == "cheque":
        return ["receive", "hold"]
    if group.status in ("submitted", "cheque_received"):
        return ["close", "hold"]
    return []


class Step(forms.Form):
    def __init__(self, op, group, items, post):
        super().__init__(post, prefix=op)
        self.op = op
        self.label = LABELS[op]
        self.allocations = []
        self.final_zero = op == "close" and group.status == "on_hold"
        if op == "submit":
            label = (
                "Cheque requisition number"
                if group.method == "cheque"
                else "External reference"
            )
            self.fields["reference"] = forms.RegexField(
                regex=r"^\S+\Z",
                max_length=50,
                label=label,
                error_messages={"invalid": "Use a unique reference without spaces."},
            )
        if op == "hold":
            self.fields["reported"] = forms.RegexField(
                label="Reported amount, if known (CAD)",
                required=False,
                regex=r"^[0-9]{1,17}(?:\.[0-9]{1,2})?\Z",
            )
        if op == "close":
            if self.final_zero:
                self.label = "Confirm final nonpayment"
            elif group.method == "cheque":
                self.label = "Confirm cheque handoff"
            self.fields["total"] = Money("Confirmed external total (CAD)", positive=False)
            for item in items:
                key = str(item.expense_id)
                self.fields["paid" + key] = Money(f"Actual for E-{key}", positive=False)
                self.fields["why" + key] = forms.CharField(
                    label=f"Reduction reason for E-{key}", required=False, max_length=500
                )
                self.allocations.append((item, self["paid" + key], self["why" + key]))
            self.fields["confirmed"] = forms.BooleanField(
                label="These are final amounts. No further payment is due."
            )
        if op in ("hold", "cancel") or self.final_zero:
            self.fields["reason"] = note("Reason · Finance only", True)
        if op == "cancel" and group.status != "draft":
            self.fields["stopped"] = forms.BooleanField(
                label="The payment was stopped and nothing was paid."
            )
        if op != "hold" and not (op == "cancel" and group.status == "draft"):
            self.fields["evidence"] = forms.CharField(
                label="Evidence reference",
                max_length=150,
                help_text="Use a receipt, confirmation or case reference. Leave out banking details.",
            )
        self.general = [f for f in self if not f.name.startswith(("paid", "why"))]

    def clean_reported(self):
        value = self.cleaned_data["reported"]
        return Money("", positive=False).clean(value) if value else None

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        if self.op == "hold":
            data["total"] = data.pop("reported")
        if self.op == "close":
            total = data["total"]
            if self.final_zero != (total == 0):
                self.add_error(
                    "total",
                    "Use zero only for documented final nonpayment on hold. Resume to record a positive payment.",
                )
            parts = {}
            for item, paid, why in self.allocations:
                amount = data.pop(paid.name)
                reason = data.pop(why.name)
                if amount > item.expense.approved_cents:
                    self.add_error(paid.name, "Exceeds approval.")
                if amount < item.expense.approved_cents and not reason:
                    self.add_error(why.name, "Explain this shortfall to the member.")
                if amount == item.expense.approved_cents and reason:
                    self.add_error(why.name, "Leave the reason blank for a full reimbursement.")
                parts[item.expense_id] = dict(amount=amount, reason=reason)
            data["items"] = parts
            allocated = sum(p["amount"] for p in parts.values())
            if allocated != total:
                raise forms.ValidationError(
                    f"Allocated {cad(allocated)} against {cad(total)}. Correct the split or place the payment on hold."
                )
        return data


def save(request, form, op, data, pk=None, last=None):
    try:
        result = call(
            "SELECT record_payment(%s,%s,%s,%s,%s)",
            [request.user.pk, pk, last, op, json.dumps(data)],
            delivery=request.delivery,
        )
    except IntegrityError:
        form.add_error(
            None,
            "Check the reference and expense selection. A reference can only be used once.",
        )
    except DatabaseError:
        return failure(request, True)
    else:
        if result == -1:
            raise PermissionDenied
        if result == -2:
            return failure(request)
        if result in (-3, "overflow"):
            form.add_error(None, "The total exceeds the supported range. Use smaller groups.")
        elif result == -4:
            form.add_error(None, "Check every allocation and the confirmed total.")
        elif result == -5:
            form.add_error(None, "That reference has already been recorded.")
        else:
            messages.success(request, f"Payment P-{result} saved.")
            return redirect("payment", pk=result)


@never_cache
@private_view
@require_http_methods(["GET", "POST"])
def payments(request):
    authorize(request)
    post = request.method == "POST"
    previous = original(request) if post else {}
    eligible = (
        ApprovedExpense.objects.exclude(request__owner=request.user)
        .filter(request__status="approved")
        .exclude(
            pk__in=ApprovedExpense.objects.filter(
                groupitem__isnull=False, groupitem__released_at=None
            )
        )
        .annotate(version=Max("groupitem__pk"))
        .select_related("request__owner", "decision__review__revision")
        .order_by("request__owner_id", "pk")
    )
    batches = []
    for member, rows in groupby(eligible, key=lambda e: e.request.owner_id):
        rows = list(rows)
        versions = {str(e.pk): e.version or 0 for e in rows}
        bound = post and previous.get("member") == member
        form = Draft(request.POST if bound else None, prefix=str(member))
        chosen = request.POST.getlist("expense") if bound else []
        if bound:
            if not chosen or len(set(chosen)) != len(chosen):
                form.add_error(None, "Select one or more expenses once each.")
            elif len(chosen) > (settings.DATA_UPLOAD_MAX_NUMBER_FIELDS - 10) // 2:
                form.add_error(
                    None,
                    "Select fewer expenses so the final allocation form fits in one submission.",
                )
            elif any(
                k not in versions or previous["versions"].get(k) != versions[k] for k in chosen
            ):
                return failure(request)
            elif form.is_valid():
                response = save(
                    request,
                    form,
                    "draft",
                    dict(form.cleaned_data, expenses={k: versions[k] for k in chosen}),
                )
                if response:
                    return response
        batches.append(
            dict(
                owner=rows[0].request.owner,
                rows=rows,
                form=form,
                chosen=chosen,
                ticket=sign(request, member=member, versions=versions),
                bound=bound,
            )
        )
    if post and not any(b["bound"] for b in batches):
        return failure(request)
    groups = (
        PaymentGroup.objects.exclude(payee=request.user)
        .select_related("payee")
        .prefetch_related("items__expense")
        .order_by("-created_at")
    )
    for group in groups:
        group.label = STAGES[group.status]
        group.approved = sum(i.expense.approved_cents for i in group.items.all())
    return portal(
        request,
        "payments.html",
        "Payments",
        groups=groups,
        batches=batches,
        eligible=sum(e.approved_cents for e in eligible),
        status=400 if post else 200,
    )


@never_cache
@private_view
@require_http_methods(["GET", "POST"])
def payment(request, pk):
    authorize(request)
    if pk > 2**63 - 1:
        raise Http404
    group = (
        PaymentGroup.objects.exclude(payee=request.user)
        .select_related("payee")
        .filter(pk=pk)
        .first()
    )
    if not group:
        raise Http404
    events = list(group.events.select_related("actor").order_by("-pk"))
    items = list(
        group.items.select_related("expense__decision__review__revision").order_by("expense_id")
    )
    state = dict(group=pk, last=events[0].pk if events else None)
    post = request.method == "POST"
    chosen = request.POST.get("op")
    options = transitions(group, any(e.status == "cheque_received" for e in events))
    if post and (original(request) != state or chosen not in options):
        return failure(request)
    forms = []
    for op in options:
        form = Step(op, group, items, request.POST if chosen == op else None)
        if chosen == op and form.is_valid():
            response = save(request, form, op, form.cleaned_data, pk, state["last"])
            if response:
                return response
        if form.is_bound and op == "close":
            # Preserve allocations after an error, but require fresh confirmation
            # even when the browser has scripting disabled.
            form.data = form.data.copy()
            form.data.pop("close-confirmed", None)
        forms.append(form)
    totals = dict(
        AuditEvent.objects.filter(
            target_type="payment_event", target_id__in=[e.pk for e in events]
        ).values_list("target_id", "new_values__group_cents")
    )
    for event in events:
        event.label = STAGES[event.status]
        event.reported = totals.get(event.pk)
    return portal(
        request,
        "payment.html",
        f"Payment P-{pk}",
        group=group,
        events=events,
        items=items,
        stage=STAGES[group.status],
        steps=forms,
        ticket=sign(request, **state),
        approved=sum(i.expense.approved_cents for i in items),
        requested=sum(i.expense.decision.review.revision.requested_cents for i in items),
        status=400 if post else 200,
    )
