"""Authenticated owner-only pages, including when the member also works in Finance."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.db.models import Max, OuterRef, Prefetch
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from accounts.delivery import private_view
from accounts.portal import portal

from .models import (
    AccessLog,
    GroupItem,
    PaymentStatus,
    ReceiptFile,
    RequestStatus,
    Review,
    Revision,
)
from .submission import Conflict, PurchaseForm, available, submit, ticket, unpack


def dollars(cents):
    return ("-" if cents < 0 else "") + f"{abs(cents) // 100}.{abs(cents) % 100:02d}"


def history(user):
    reviews = (
        Review.objects.select_related("decision")
        .only(
            "revision_id",
            "returned",
            "member_message",
            "reviewed_at",
            "decision__outcome",
            "decision__reason",
            "decision__decided_at",
        )
        .order_by("-reviewed_at", "-pk")
    )
    return (
        Revision.objects.filter(owner=user, request__owner=user)
        .select_related("event", "request", "request__approvedexpense")
        .prefetch_related(Prefetch("review_set", queryset=reviews, to_attr="reviews"))
        .order_by("-number")
    )


def describe(row):
    row.amount = dollars(row.requested_cents)
    row.updated = row.submitted_at
    row.message = ""
    row.was_returned = False
    if row.reviews:
        review = row.reviews[0]
        decision = getattr(review, "decision", None)
        row.updated = decision.decided_at if decision else review.reviewed_at
        row.was_returned = review.returned or bool(decision and decision.outcome == "return")
        row.message = decision.reason if decision else review.member_message
    row.editable = (
        row.request.status == RequestStatus.CORRECTION
        and row.was_returned
        and not hasattr(row.request, "approvedexpense")
    )
    row.label = {
        RequestStatus.CORRECTION: "Needs correction",
        RequestStatus.SUBMITTED: "Resubmitted" if row.number > 1 else "Submitted",
        RequestStatus.READY: "Ready for VP",
    }.get(row.request.status, row.request.get_status_display())
    return row


@never_cache
@private_view
@require_safe
def account(request):
    latest = Revision.objects.filter(request_id=OuterRef("request_id")).order_by("-number")
    rows = [describe(row) for row in history(request.user).filter(pk=latest.values("pk")[:1])]
    active = (
        GroupItem.objects.filter(
            group__payee=request.user, expense__request__owner=request.user, released_at=None
        )
        .annotate(changed=Max("group__events__occurred_at"))
        .select_related("expense", "group")
    )
    by_request = {item.expense.request_id: item for item in active}
    for row in rows:
        item = by_request.get(row.request_id)
        if item:
            row.updated = item.changed or item.group.created_at
            row.label = payment_label(item)
    rows.sort(key=lambda row: (row.editable, row.updated), reverse=True)
    # Only latest, owner-visible revisions contribute to each status subtotal.
    groups = {}
    for row in rows:
        group = groups.setdefault(row.label, {"count": 0, "cents": 0})
        group["count"] += 1
        group["cents"] += row.requested_cents
    for group in groups.values():
        group["amount"] = dollars(group["cents"])
    return portal(
        request,
        "account.html",
        "My reimbursements",
        rows=rows,
        total=dollars(sum(row.requested_cents for row in rows)),
        groups=groups,
        count=ReceiptFile.objects.filter(staged_by=request.user, request=None).count(),
    )


def owned(request, pk):
    rows = []
    if pk <= 2**63 - 1:
        rows = [
            describe(row)
            for row in history(request.user)
            .filter(request_id=pk)
            .prefetch_related("images__file")
        ]
    AccessLog.objects.create(
        actor=request.user, allowed=bool(rows), request_id=pk if rows else None
    )
    if not rows:
        raise Http404
    return rows


def payment_label(item):
    if item.group.status == PaymentStatus.CLOSED:
        if item.actual_cents == 0:
            return "Closed unpaid"
        return (
            "Paid in full"
            if item.actual_cents == item.expense.approved_cents
            else "Paid at reduced amount"
        )
    return {
        "draft": "Payment draft",
        "submitted": "Payment submitted",
        "on_hold": "Payment on hold",
        "cheque_received": "Cheque received",
    }.get(item.group.status, "Approved")


@never_cache
@private_view
@require_safe
def tracking(request, pk):
    rows = owned(request, pk)
    current = rows[0]
    expense = getattr(current.request, "approvedexpense", None)
    if expense:
        current.approved = dollars(expense.approved_cents)
        item = (
            GroupItem.objects.filter(
                expense=expense,
                released_at=None,
                group__payee=request.user,
            )
            .select_related("group")
            .first()
        )
        if item and item.group.status != PaymentStatus.CLOSED:
            current.progress = {
                "draft": "Finance is preparing your payment.",
                "submitted": "Submitted for external payment.",
                "on_hold": "Finance is checking the payment. The amount is still unconfirmed.",
                "cheque_received": "Finance received the cheque. Handoff is pending.",
            }.get(item.group.status)
            latest = item.group.events.order_by("-pk").first()
            if latest:
                current.updated = latest.occurred_at
        elif item and item.actual_cents is not None:
            current.paid = dollars(item.actual_cents)
            current.shortfall = item.shortfall_reason
            current.updated = item.group.completed_at
            current.outcome = payment_label(item)
        if item:
            current.label = payment_label(item)
            current.method = {
                "cheque": "Cheque",
                "e_transfer": "E-transfer",
                "other": "Other payment",
            }[item.group.method]
    return portal(request, "tracking.html", f"Request R-{pk}", current_row=current, rows=rows)


def conflict(request):
    return render(
        request,
        "error.html",
        {
            "heading": "Check the latest request",
            "guidance": "This form is out of date. Check your overview for the latest version. You can only edit returned purchases.",
        },
        status=409,
    )


def confirmation(request, pk, created, another):
    if not created:
        messages.info(request, f"R-{pk} was already saved. No further changes were made.")
    else:
        messages.success(request, f"R-{pk} submitted for review.")
    if another and created:
        return redirect(f"{reverse('purchase')}?after={pk}")
    return redirect("tracking", pk=pk)


@never_cache
@private_view
@require_http_methods(["GET", "POST"])
def purchase(request, pk=None):
    user = request.user
    previous = owned(request, pk)[0] if pk is not None else None
    expected = previous.pk if previous else None
    posting = request.method == "POST"
    if posting:
        token = request.POST.get("ticket", "")
        try:
            base, key = unpack(user, pk, token)
        except Conflict:
            return conflict(request)
        existing = Revision.objects.filter(owner=user, submission_key=key).first()
        if existing:
            return confirmation(request, existing.request_id, False, False)
        if base != expected:
            return conflict(request)
    else:
        token = ticket(user, pk, expected)
    if previous and not previous.editable:
        return conflict(request)

    initial = {"contact": user.email}
    selected = []
    after = request.GET.get("after")
    if previous:
        initial.update(
            event=previous.event_id,
            purpose=previous.purpose,
            amount=previous.amount,
            contact=previous.contact,
        )
        selected = [str(i.file_id) for i in previous.images.all()]
    elif not posting and after and after.isascii() and after.isdigit() and len(after) <= 19:
        source = owned(request, int(after))[0]
        initial.update(event=source.event_id, contact=source.contact)

    form = PurchaseForm(request.POST if posting else None, initial=initial)
    status = 200
    error = None
    if posting:
        status = 400
        selected = request.POST.getlist("evidence")
        if form.is_valid():
            try:
                if set(request.FILES) - {"images"}:
                    raise ValidationError("Choose receipt images using the file picker.")
                result, created = submit(
                    user,
                    previous,
                    key,
                    form.cleaned_data,
                    selected,
                    request.FILES.getlist("images"),
                    delivery=request.delivery,
                )
            except Conflict:
                return conflict(request)
            except ValidationError as exc:
                error = exc.messages[0]
            except OSError, DatabaseError:
                status = 503
                form.add_error(
                    None,
                    "We couldn’t confirm the save. Check your overview before trying again.",
                )
            else:
                return confirmation(
                    request,
                    result,
                    created,
                    not previous and request.POST.get("action") == "another",
                )
    # Retain the submitted order of existing images when a member edits only text.
    stages = available(user, None).order_by("id")
    return portal(
        request,
        "purchase.html",
        f"Correct R-{pk}" if previous else "New purchase",
        status=status,
        form=form,
        previous=previous,
        ticket=token,
        selected=selected,
        error=error,
        stages=stages,
        events=form.fields["event"].queryset.exists(),
    )
