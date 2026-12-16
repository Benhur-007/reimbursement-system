"""Read the same purchase snapshot for the screen and CSV."""

import csv
import unicodedata
from collections import defaultdict, namedtuple
from dataclasses import dataclass

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import InvalidPage, Paginator
from django.db import connection, transaction
from django.http import HttpResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from accounts.delivery import FinanceDelivery
from accounts.portal import portal

from .finance import MODELS
from .member import dollars
from .models import RequestStatus

DIMENSIONS = {"event": "Event", "category": "Category", "fund": "Funding source"}
STATES = {
    "": "All purchases",
    "pending": "Awaiting review or correction",
    "rejected": "Rejected",
    "approved": "All approvals",
    "open": "Approved but unpaid",
    "unassigned": "Needs grouping",
    "draft": "Payment draft",
    "submitted": "Payment submitted",
    "cheque_received": "Cheque received",
    "on_hold": "On hold",
    "full": "Paid in full",
    "reduced": "Paid at reduced amount",
    "zero": "Closed unpaid",
}


class Filters(forms.Form):
    basis = forms.ChoiceField(
        label="Date range by",
        choices=[
            ("", "Submission"),
            ("approved_on", "Approval"),
            ("completed", "Payment completion"),
        ],
        required=False,
    )
    start = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    end = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    state = forms.ChoiceField(label="Status", choices=STATES, required=False)

    def __init__(self, data):
        super().__init__(data)
        for key, label in DIMENSIONS.items():
            catalog = MODELS[key].objects.order_by("name", "pk")
            choices = [
                (item.pk, item.name if key == "category" else f"{item.name} · {item.term}")
                for item in catalog
            ]
            self.fields[key] = forms.ChoiceField(
                label=label, choices=[("", "All"), *choices], required=False
            )

    def clean(self):
        data = super().clean()
        if any(
            k not in self.fields and k != "page" or len(v) != 1 for k, v in self.data.lists()
        ):
            raise forms.ValidationError("Unknown or repeated filter. Reset and try again.")
        if data.get("start") and data.get("end") and data["start"] > data["end"]:
            self.add_error("end", "Choose the start date or later.")


# The two scalar lookups select at most one revision and review. The partial
# unique index on unreleased items keeps cancelled groups out of this join.
PURCHASES = """
SELECT q.id AS pk, q.owner_id, q.status, v.number, v.requested_cents AS requested,
       (v.submitted_at AT TIME ZONE 'America/Vancouver')::date AS submitted,
       v.event_id, b.name AS event, b.term, r.category_id, c.name AS category,
       r.purchased_on, e.id AS expense, e.fund_id, f.name AS fund,
       (e.approved_at AT TIME ZONE 'America/Vancouver')::date AS approved_on,
       u.approved_cents AS approved, u.paid, g.id AS payment, g.status AS stage,
       (g.completed_at AT TIME ZONE 'America/Vancouver')::date AS completed
FROM ledger_request q
LEFT JOIN ledger_approvedexpense e ON e.request_id=q.id
LEFT JOIN finance_usage u ON u.id=e.id
LEFT JOIN ledger_decision d ON d.id=e.decision_id
LEFT JOIN ledger_review decided ON decided.id=d.review_id
JOIN ledger_revision v ON v.id=coalesce(decided.revision_id, (
    SELECT id FROM ledger_revision WHERE request_id=q.id ORDER BY number DESC LIMIT 1))
JOIN ledger_eventbudget b ON b.id=v.event_id
LEFT JOIN ledger_review r ON r.id=coalesce(d.review_id, (
    SELECT id FROM ledger_review WHERE revision_id=v.id ORDER BY reviewed_at DESC,id DESC LIMIT 1))
LEFT JOIN ledger_category c ON c.id=r.category_id
LEFT JOIN ledger_fundingsource f ON f.id=e.fund_id
LEFT JOIN ledger_groupitem i ON i.expense_id=e.id AND i.released_at IS NULL
LEFT JOIN ledger_paymentgroup g ON g.id=i.group_id
ORDER BY q.id DESC
"""


def purchases(filters):
    with connection.cursor() as cursor:
        cursor.execute(PURCHASES)
        Row = namedtuple("Row", [col.name for col in cursor.description] + ["state", "label"])
        for values in cursor:
            row = Row(*values, None, None)
            day = getattr(row, filters["basis"] or "submitted")
            if (
                not day
                or (filters["start"] and day < filters["start"])
                or (filters["end"] and day > filters["end"])
            ):
                continue
            if any(
                filters[k] and filters[k] != str(getattr(row, k + "_id")) for k in DIMENSIONS
            ):
                continue
            states = {""}
            if row.approved is None:
                state = "rejected" if row.status == "rejected" else "pending"
                label = (
                    "Awaiting VP"
                    if row.status == RequestStatus.READY
                    else RequestStatus(row.status).label
                )
            else:
                states.add("approved")
                if row.paid is None:
                    states.add("open")
                    state = row.stage or "unassigned"
                elif row.paid == 0:
                    state = "zero"
                else:
                    state = "full" if row.paid == row.approved else "reduced"
                label = STATES[state]
            if filters["state"] in states | {state}:
                yield row._replace(state=state, label=label)


@dataclass
class Totals:
    count: int = 0
    requested: int = 0
    approved: int = 0
    reserved: int = 0
    paid: int = 0
    internal: int = 0
    external: int = 0

    def add(self, row):
        self.count += 1
        self.requested += row.requested
        if row.approved is None:
            return
        self.approved += row.approved
        self.internal += row.requested - row.approved
        if row.paid is None:
            self.reserved += row.approved
        else:
            self.paid += row.paid
            self.external += row.approved - row.paid


def summarize(rows):
    total = Totals()
    groups = {key: defaultdict(Totals) for key in DIMENSIONS}
    months = defaultdict(Totals)
    rejected = Totals()
    for row in rows:
        total.add(row)
        if row.state == "rejected":
            rejected.add(row)
        for key in DIMENSIONS:
            name = getattr(row, key)
            if name and key != "category":
                name += " · " + row.term
            groups[key][getattr(row, key + "_id"), name or "—"].add(row)
        if row.approved_on:
            opening = months[row.approved_on.replace(day=1)]
            opening.approved += row.approved
            opening.reserved += row.approved
            if row.paid is not None:
                closure = months[row.completed.replace(day=1)]
                closure.paid += row.paid
                closure.external += row.approved - row.paid
                closure.reserved -= row.approved
    activity = sorted(months.items())
    outstanding = 0
    for _, month in activity:
        outstanding += month.reserved
        month.reserved = outstanding
    breakdowns = [
        (
            DIMENSIONS[k],
            sorted(
                ((name, t) for (_, name), t in group.items()),
                key=lambda pair: -pair[1].approved,
            ),
        )
        for k, group in groups.items()
    ]
    return dict(total=total, rejected=rejected, breakdowns=breakdowns, activity=activity[::-1])


def safe_text(value):
    if not value:
        return ""
    text = " ".join(value.splitlines()).replace("\t", " ")
    # Ignore invisible prefixes and full-width operators when checking text.
    visible = "".join(
        c
        for c in unicodedata.normalize("NFKC", text)
        if not unicodedata.category(c).startswith("C")
    ).lstrip()
    return "'" + text if visible.startswith(("=", "+", "-", "@")) else text


def export(rows):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="purchases.csv"'
    writer = csv.writer(response, quoting=csv.QUOTE_ALL)
    writer.writerow(
        [
            "Request",
            "Revision",
            "Expense",
            "Payment",
            "Status",
            "Submitted",
            "Purchased",
            "Approved on",
            "Completed",
            "Event",
            "Term",
            "Category",
            "Funding source",
            "Requested CAD",
            "Approved CAD",
            "Reserved CAD",
            "Reimbursed CAD",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                f"R-{r.pk}",
                r.number,
                f"E-{r.expense}" if r.expense else "",
                f"P-{r.payment}" if r.payment else "",
                r.label,
                r.submitted,
                r.purchased_on,
                r.approved_on,
                r.completed,
                safe_text(r.event),
                safe_text(r.term),
                safe_text(r.category),
                safe_text(r.fund),
                dollars(r.requested),
                dollars(r.approved) if r.approved is not None else "",
                dollars(r.approved if r.paid is None else 0) if r.approved is not None else "",
                dollars(r.paid) if r.paid is not None else "",
            ]
        )
    return response


@never_cache
@login_required
@require_safe
def reports(request, download=False):
    delivery = FinanceDelivery(request)
    response = build_report(request, download)
    # HTML and CSV are fully buffered. Discard the entire response on failure.
    with transaction.atomic():
        if not delivery.valid():
            raise PermissionDenied
        return response


def build_report(request, download):
    form = Filters(request.GET)
    context = {}
    if form.is_valid() and download and "page" in request.GET:
        form.add_error(None, "Downloads include all matching pages. Remove the page filter.")
    if form.is_valid():
        rows = purchases(form.cleaned_data)
        if download:
            return export(rows)
        results = list(rows)
        try:
            page = Paginator(results, 25).page(request.GET.get("page", "1"))
        except InvalidPage:
            form.add_error(None, "Invalid page. Apply filters again.")
        else:
            context = dict(page=page, **summarize(results))
    return portal(
        request,
        "finance/reports.html",
        "Reports",
        form=form,
        status=400 if form.errors else 200,
        **context,
    )
