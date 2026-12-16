"""The server signs the exact revision, review and available balances shown to Finance."""

import json

from django.conf import settings
from django.contrib import messages
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, DataError, IntegrityError, connection, transaction
from django.db.models import OuterRef
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from accounts.access import FINANCE
from accounts.delivery import private_view
from accounts.portal import portal

from .finance_forms import CATALOG, Approval, Catalog, Feedback, Verification, note
from .member import dollars
from .models import (
    AccessLog,
    ApprovedExpense,
    Category,
    EventBudget,
    FundingSource,
    GroupItem,
    Revision,
    Role,
)
from .models import RequestStatus as Status
from .storage import read_verified
from .templatetags.finance import cad


def authorize(request, vp_only=False):
    grants = {role for _, role in request.delivery.grants}
    if not grants & FINANCE or vp_only and Role.VP not in grants:
        raise PermissionDenied
    return Role.VP in grants


def sign(request, **state):
    return signing.dumps([request.user.pk, state], salt="finance", compress=True)


def original(request):
    try:
        actor, state = signing.loads(
            request.POST.get("ticket", ""), salt="finance", max_age=3600
        )
    except signing.BadSignature:
        return {}
    return state if actor == request.user.pk else {}


def failure(request, busy=False):
    return render(
        request,
        "error.html",
        {
            "heading": "Couldn’t confirm the change" if busy else "This page is out of date",
            "guidance": "Check the current record before trying again."
            if busy
            else "Open the record again to see the latest details.",
        },
        status=503 if busy else 409,
    )


def balances():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT kind,id,allocation,reserved,spent,available FROM finance_balances"
        )
        return {(kind, pk): list(map(int, amounts)) for kind, pk, *amounts in cursor}


def call(sql, params, *, delivery=None):
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(sql, params)
            result = cursor.fetchone()[0]
            if delivery:
                delivery.check_write()
    except DataError as exc:
        if getattr(exc.__cause__, "sqlstate", None) == "22003":
            return "overflow"
        raise
    if result == "denied":
        raise PermissionDenied
    return result


@never_cache
@private_view
@require_safe
def queue(request):
    authorize(request)
    latest = Revision.objects.filter(request_id=OuterRef("request_id")).order_by("-number")
    rows = (
        Revision.objects.filter(pk=latest.values("pk")[:1])
        .exclude(owner=request.user)
        .exclude(request__status=Status.APPROVED)
        .select_related("event", "owner", "request")
        .order_by("submitted_at", "pk")
    )
    stages = {
        "review": ("To verify", [Status.SUBMITTED, Status.IN_REVIEW]),
        "vp": ("VP decision", [Status.READY]),
        "member": ("With member", [Status.CORRECTION]),
        "closed": ("Rejected", [Status.REJECTED]),
    }
    active = request.GET.get("stage", "open")
    tabs = []
    for key, (name, states) in stages.items():
        batch = [r for r in rows if r.request.status in states]
        tabs.append((key, name, len(batch), dollars(sum(r.requested_cents for r in batch))))
        for row in batch:
            row.stage = key
            row.label = name
            row.amount = dollars(row.requested_cents)
    visible = [
        r
        for r in rows
        if (r.stage in ("review", "vp") if active == "open" else r.stage == active)
    ]
    return portal(
        request, "finance/queue.html", "Review queue", rows=visible, tabs=tabs, active=active
    )


def warnings_for(row, values):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT finance_warnings(%s,%s,%s,%s)",
            [row.pk, values.get("total"), values.get("subtotal"), values.get("tax")],
        )
        return cursor.fetchone()[0]


RESULTS = {
    "forward": "Verified and sent for a VP decision.",
    "approve": "Approved and added to the Internal Log.",
    "return": "Sent back to the member for correction.",
    "reject": "Rejected. The member can see your explanation.",
    "reopen": "Reopened for correction.",
}
ERRORS = {
    "overflow": "This change would exceed the supported balance range. No changes were saved.",
    "inactive": "Check the event, category and funding source. They must be active and funding must match the event term.",
    "balance": "Balances changed. Reload and confirm the updated amounts.",
    "amount": "Approval cannot exceed the requested amount.",
    "reason": "Explain the reduction to the member.",
    "overrun": "This exceeds the available balance. Explain why the club can cover the difference.",
    "in_use": "Change the default funding for active events before deactivating this source.",
    "warnings": "The warnings changed. Reload and check them before continuing.",
}


@never_cache
@private_view
@require_http_methods(["GET", "POST"])
def verification(request, pk):
    vp = authorize(request)
    rows = (
        list(
            Revision.objects.filter(request_id=pk)
            .select_related("owner", "request", "event")
            .prefetch_related(
                "images__file",
                "review_set__reviewer",
                "review_set__decision__decided_by",
                "review_set__category",
                "reviewflag_set",
            )
            .order_by("-number")
        )
        if pk <= 2**63 - 1
        else []
    )
    if not rows or rows[0].owner_id == request.user.pk:
        AccessLog.objects.create(actor=request.user, allowed=False)
        raise Http404
    AccessLog.objects.create(actor=request.user, allowed=True, request_id=pk)
    row = rows[0]
    row.amount = dollars(row.requested_cents)
    for revision in rows:
        revision.reviews = sorted(
            revision.review_set.all(), key=lambda r: (r.reviewed_at, r.pk), reverse=True
        )
    review = row.reviews[0] if row.reviews else None
    status = row.request.status
    verify = status in (Status.SUBMITTED, Status.IN_REVIEW)
    decide = vp and status == Status.READY
    reopen = vp and status == Status.REJECTED
    state = dict(purchase=pk, rev=row.pk, review=review.pk if review else None, status=status)
    post = request.method == "POST"
    op = request.POST.get("op")
    previous = original(request) if post else {}
    if post:
        if previous.get("record") != state:
            return failure(request)
        if op not in RESULTS or not (
            verify
            and op in ("forward", "return")
            or decide
            and op in ("approve", "reject", "return")
            or reopen
            and op == "reopen"
        ):
            raise PermissionDenied
    entering = op in ("forward", "approve")
    data = request.POST if entering else None
    feedback = Feedback(request.POST if post and not entering else None, prefix="message")
    form = None
    limits = {}
    values = {}
    if verify:
        form = Verification(data)
        if data is not None:
            form.is_valid()
            values = form.cleaned_data
    elif decide:
        amounts = balances()
        limits["event"] = amounts["event", row.event_id][-1]
        choices = []
        for fund in FundingSource.objects.filter(term=row.event.term, active=True).order_by(
            "name"
        ):
            if ("fund", fund.pk) not in amounts:
                continue
            available = amounts["fund", fund.pk][-1]
            limits[str(fund.pk)] = available
            choices.append((fund.pk, f"{fund.name} · {cad(available)}"))
        form = Approval(data, row, choices)
        values = dict(
            total=review.verified_cents, subtotal=review.subtotal_cents, tax=review.tax_cents
        )
    flags = (
        [
            f
            for f in warnings_for(row, values)
            if f not in {r.kind for r in row.reviewflag_set.all()}
        ]
        if form
        else []
    )
    if flags:
        form.fields["resolution"] = note(
            "How did you check these warnings? · Finance only", True
        )
        if data is not None:
            form.full_clean()
    if post:
        selected = form if entering else feedback
        if selected.is_valid():
            clean = selected.cleaned_data.copy()
            if entering:
                clean["warnings"] = previous.get("warnings")
                if flags and clean["warnings"] != flags:
                    selected.add_error(
                        "resolution", "Check the new warnings before continuing."
                    )
            if op == "approve":
                old = previous["limits"]
                clean.update(event_left=old.get("event"), fund_left=old.get(str(clean["fund"])))
                if (
                    clean["event_left"] != limits["event"]
                    or clean["fund_left"] != limits[str(clean["fund"])]
                ):
                    selected.add_error(
                        None, "Balances changed. Check the new figures and confirm again."
                    )
            if not selected.errors:
                try:
                    if entering:
                        for image in row.images.all():
                            read_verified(image.file)
                    result = call(
                        "SELECT finance_action(%s,%s,%s,%s,%s,%s)",
                        [
                            request.user.pk,
                            pk,
                            row.pk,
                            state["review"],
                            op,
                            json.dumps(clean, default=str),
                        ],
                        delivery=request.delivery,
                    )
                except OSError:
                    selected.add_error(
                        None,
                        "A receipt is missing or damaged. Return the request for a replacement.",
                    )
                except DatabaseError:
                    return failure(request, True)
                else:
                    if result == "ok":
                        messages.success(request, f"R-{pk} · {RESULTS[op]}")
                        return (
                            redirect("verification", pk=pk)
                            if vp and op == "forward"
                            else redirect("log" if op == "approve" else "queue")
                        )
                    if result not in ERRORS:
                        return failure(request)
                    selected.add_error(None, ERRORS[result])
    if post and decide and entering:
        # The VP must explicitly reconfirm after a validation or snapshot change.
        form.data = form.data.copy()
        form.data.pop("checked", None)
    return portal(
        request,
        "finance/review.html",
        f"Request R-{pk}",
        row=row,
        older=rows[1:],
        review=review,
        form=form,
        feedback=feedback,
        flags=flags,
        verify=verify,
        assistance=verify and bool(settings.RECEIPT_PROVIDER),
        decide=decide,
        reopen=reopen,
        event_left=cad(limits.get("event", 0)),
        projection={key: str(value) for key, value in limits.items()},
        ticket=sign(request, record=state, warnings=flags, limits=limits),
        status=400 if post else 200,
    )


@never_cache
@private_view
@require_safe
def log(request):
    authorize(request)
    expenses = ApprovedExpense.objects.select_related(
        "request__owner",
        "decision__review__revision__event",
        "decision__review__category",
        "fund",
        "decision__decided_by",
    ).order_by("-approved_at", "-pk")
    with connection.cursor() as cursor:
        cursor.execute("SELECT id,paid FROM finance_usage")
        paid = dict(cursor.fetchall())

    active = {
        i.expense_id: i.group
        for i in GroupItem.objects.filter(released_at=None).select_related("group")
    }
    total = 0
    actual = 0
    pending = 0
    for expense in expenses:
        expense.payment = active.get(expense.pk)
        expense.row = expense.decision.review.revision
        total += expense.approved_cents
        expense.approved = dollars(expense.approved_cents)
        confirmed = paid.get(expense.pk)
        if confirmed is None:
            pending += expense.approved_cents
        else:
            expense.actual = dollars(confirmed)
            actual += confirmed
    return portal(
        request,
        "finance/log.html",
        "Internal Log",
        expenses=expenses,
        total=dollars(total),
        actual=dollars(actual),
        pending=dollars(pending),
    )


MODELS = {"event": EventBudget, "fund": FundingSource, "category": Category}


@never_cache
@private_view
@require_safe
def budgets(request):
    authorize(request)
    amounts = balances()
    groups = []
    for kind, title in (("event", "Event budgets"), ("fund", "Funding sources")):
        entries = MODELS[kind].objects.order_by("-active", "-term", "name")
        if kind == "event":
            entries = entries.select_related("default_fund")
        rows = []
        for item in entries:
            if (kind, item.pk) not in amounts:
                continue
            allocation, reserved, spent, available = amounts[kind, item.pk]
            rows.append(
                dict(
                    item=item,
                    allocation=dollars(allocation),
                    reserved=dollars(reserved),
                    spent=dollars(spent),
                    available=cad(available),
                    over=available < 0,
                    maximum=allocation,
                    used=reserved + spent,
                )
            )
        groups.append((kind, title, rows))
    return portal(
        request,
        "finance/budgets.html",
        "Budgets & funding",
        groups=groups,
        categories=Category.objects.order_by("-active", "name"),
    )


@never_cache
@private_view
@require_http_methods(["GET", "POST"])
def catalog(request, kind, pk=None):
    authorize(request, True)
    if kind not in MODELS or pk and pk > 2**63 - 1:
        raise Http404
    current = None
    if pk is not None:
        current = MODELS[kind].objects.filter(pk=pk).values().first()
        if not current:
            raise Http404
    post = request.method == "POST"
    state = dict(kind=kind, current=current)
    form = Catalog(request.POST if post else None, kind, current)
    if post:
        if original(request) != state:
            return failure(request)
        if form.is_valid():
            try:
                result = call(
                    "SELECT finance_catalog(%s,%s,%s,%s,%s)",
                    [
                        request.user.pk,
                        kind,
                        pk,
                        json.dumps(current) if current else None,
                        json.dumps(form.cleaned_data),
                    ],
                    delivery=request.delivery,
                )
            except IntegrityError:
                form.add_error(None, "Check for a duplicate name or a different funding term.")
            except DatabaseError:
                return failure(request, True)
            else:
                if result == "ok":
                    messages.success(request, f"{form.cleaned_data['name']} saved.")
                    return redirect("budgets")
                if result not in ERRORS:
                    return failure(request)
                form.add_error(None, ERRORS[result])
    title = ("Edit " if current else "Add ") + CATALOG[kind]
    return portal(
        request,
        "finance/catalog.html",
        title,
        form=form,
        kind=kind,
        ticket=sign(request, **state),
        status=400 if post else 200,
    )
