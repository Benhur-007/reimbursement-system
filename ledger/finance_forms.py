from django import forms
from django.core.exceptions import ValidationError

from .models import Category, FundingSource


class Money(forms.RegexField):
    def __init__(self, label, *, positive=True):
        self.positive = positive
        super().__init__(
            label=label,
            regex=r"^[0-9]{1,17}(?:\.[0-9]{1,2})?\Z",
            widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0.00"}),
            error_messages={"invalid": "Use dollars and up to two decimal places."},
        )

    def clean(self, value):
        whole, _, fraction = super().clean(value).partition(".")
        cents = int(whole) * 100 + int(fraction.ljust(2, "0"))
        if cents > 2**63 - 1 or self.positive and not cents:
            raise ValidationError("Enter a positive amount within the supported range.")
        return cents


def note(label, required=False):
    return forms.CharField(
        label=label,
        required=required,
        max_length=1500,
        widget=forms.Textarea(attrs={"rows": 2}),
    )


class Verification(forms.Form):
    merchant = forms.CharField(max_length=150)
    date = forms.DateField(
        label="Purchase date", widget=forms.DateInput(attrs={"type": "date"})
    )
    subtotal = Money("Subtotal", positive=False)
    tax = Money("Tax", positive=False)
    total = Money("Receipt total")
    category = forms.TypedChoiceField(coerce=int)
    note = note("Private Finance note (optional)")
    checked = forms.BooleanField(label="I checked every image in this revision.")

    def __init__(self, data):
        super().__init__(data)
        self.fields["category"].choices = [
            ("", "Choose a category"),
            *Category.objects.filter(active=True).order_by("name").values_list("pk", "name"),
        ]


class Approval(forms.Form):
    fund = forms.TypedChoiceField(label="Funding source · available", coerce=int)
    amount = Money("Approve (CAD)")
    reason = note("Message to member", False)
    overrun = note("Overrun justification · Finance only")
    checked = forms.BooleanField(label="I confirm the amount and funding source.")

    def __init__(self, data, row, funds):
        super().__init__(
            data, initial={"fund": row.event.default_fund_id, "amount": row.amount}
        )
        self.fields["fund"].choices = [("", "Choose funding"), *funds]
        self.fields["reason"].help_text = "Required if you approve less than requested."
        self.fields["overrun"].help_text = "Required if the amount exceeds either balance."


class Feedback(forms.Form):
    reason = note("What should the member know?", True)


CATALOG = {"fund": "funding source", "event": "event budget", "category": "category"}


class Catalog(forms.Form):
    name = forms.CharField(max_length=100)
    term = forms.CharField(
        max_length=20, help_text="Use the same term for an event and its funding source."
    )
    amount = Money("Allocation (CAD)", positive=False)
    fund = forms.TypedChoiceField(coerce=int, label="Default funding source")
    active = forms.BooleanField(required=False, initial=True)
    reason = note("Reason for this change", True)

    def __init__(self, data, kind, current):
        initial = dict(current or {})
        if current:
            if kind != "category":
                from .member import dollars

                initial["amount"] = dollars(
                    current.get("limit_cents", current.get("opening_cents"))
                )
            initial["fund"] = current.get("default_fund_id")
        super().__init__(data, initial=initial)
        if kind == "category":
            del self.fields["term"], self.fields["amount"]
        if kind != "event":
            del self.fields["fund"]
        else:
            funds = FundingSource.objects.filter(active=True).order_by("-term", "name")
            self.fields["fund"].choices = [
                ("", "Choose funding"),
                *((f.pk, f"{f.name} · {f.term}") for f in funds),
            ]
        for field in ("name", "term"):
            if current and field in self.fields:
                self.fields[field].disabled = True
