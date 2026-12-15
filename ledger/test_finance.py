from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from threading import Barrier

import psycopg
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connections, transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (
    ApprovedExpense,
    Category,
    Decision,
    GroupItem,
    Method,
    Outcome,
    PaymentEvent,
    PaymentGroup,
    PaymentStatus,
    RequestStatus,
    Review,
    ReviewFlag,
)
from .scenarios import PurchaseCase
from .test_permissions import connect_as


class FinancialTests(PurchaseCase):
    def setUp(self):
        super().setUp()
        self.category = Category.objects.create(name="Workshop materials")

    def review(self, revision, reviewer=None):
        return Review.objects.create(
            revision=revision,
            reviewer=reviewer or self.other,
            category=self.category,
            merchant="Fir Street Stationery",
            purchased_on=date(2026, 11, 4),
            verified_cents=revision.requested_cents,
        )

    @transaction.atomic
    def approve(self, review, amount, *, request=None, **overrides):
        fields = dict(
            review=review,
            decided_by=self.other,
            outcome=Outcome.APPROVE,
            event_available_cents=50_000,
            fund_available_cents=250_000,
        )
        decision = Decision.objects.create(**(fields | overrides))
        request = request or review.revision.request
        request.status = RequestStatus.APPROVED
        request.save()
        return ApprovedExpense.objects.create(
            decision=decision,
            request=request,
            fund=self.event.default_fund,
            approved_cents=amount,
        )

    @transaction.atomic
    def draft(self, *expenses, **overrides):
        group = PaymentGroup.objects.create(
            **(dict(payee=self.owner, method=Method.TRANSFER) | overrides)
        )
        for expense in expenses:
            GroupItem.objects.create(group=group, expense=expense)
        return group

    @transaction.atomic
    def settle(self, group, total, amounts, *, reason="", evidence="Confirmation 324"):
        for item, amount in zip(group.items.order_by("pk"), amounts, strict=True):
            item.actual_cents = amount
            if amount != item.expense.approved_cents:
                item.shortfall_reason = reason
            item.save()
        PaymentEvent.objects.create(
            group=group,
            actor=self.other,
            status=PaymentStatus.CLOSED,
            evidence_reference=evidence,
        )
        group.confirmed_total_cents = total
        group.completed_at = timezone.now()
        group.status = PaymentStatus.CLOSED
        group.save()

    def test_owner_reads_only_final_allocation_and_shared_reasons(self):
        row = self.purchase()
        expense = self.approve(
            self.review(row),
            9000,
            reason="Personal items",
            event_available_cents=8000,
            overrun_reason="Private overrun",
        )
        group = self.draft(expense)
        self.client.force_login(self.owner)
        url = f"/purchases/{row.request_id}/"
        page = self.client.get(url)
        self.assertContains(page, "$90.00")
        self.assertNotContains(page, "Private overrun")
        self.assertNotContains(page, "$0.00")
        self.settle(group, 8500, [8500], reason="Delivery excluded")
        page = self.client.get(url)
        for text in ("$85.00", "Personal items", "Delivery excluded", "Paid at reduced amount"):
            self.assertContains(page, text)
        self.assertNotContains(page, "Private overrun")

    def test_unreadable_return_needs_message_but_no_invented_verified_data(self):
        fields = dict(revision=self.purchase(), reviewer=self.other)
        with self.assertRaises(IntegrityError):
            Review.objects.create(**fields)
        with self.assertRaises(IntegrityError):
            Review.objects.create(**fields, returned=True)
        returned = Review.objects.create(
            **fields, returned=True, member_message="Please replace the blurred image."
        )
        with self.assertRaises(IntegrityError):
            self.approve(returned, 10_000)

    def test_review_owner_stale_evidence_and_unresolved_flags(self):
        original = self.purchase()
        with self.assertRaises(IntegrityError):
            self.review(original, self.owner)
        old_review = self.review(original)
        updated = self.purchase(request=original.request)
        with self.assertRaises(IntegrityError):
            self.approve(old_review, 10_000)
        review = self.review(updated)
        with self.assertRaises(IntegrityError):
            self.approve(review, 10_000, decided_by=self.owner)
        ReviewFlag.objects.create(revision=updated, kind="duplicate", source="rule")
        with self.assertRaises(IntegrityError):
            self.approve(review, 10_000)
        self.assertFalse(Decision.objects.exists())

    def test_approval_bounds_linkage_reasons_and_retries(self):
        review = self.review(self.purchase())
        neighbour = self.purchase().request
        for amount, kwargs in (
            (0, {"reason": "Excluded"}),
            (10_001, {}),
            (9_000, {"reason": " "}),
            (10_000, {"request": neighbour}),
            (10_000, {"outcome": Outcome.REJECT, "reason": "Personal"}),
            (9_000, {"reason": "Personal", "event_available_cents": 8_000}),
            (9_000, {"reason": "Personal", "fund_available_cents": 8_000}),
        ):
            with self.assertRaises(IntegrityError):
                self.approve(review, amount, **kwargs)
        self.assertFalse(Decision.objects.exists())
        self.approve(
            review,
            9_000,
            reason="Personal",
            event_available_cents=8_000,
            overrun_reason="Extra enrolment",
        )
        for repeat in (review, self.review(review.revision)):
            with self.assertRaises(IntegrityError):
                self.approve(repeat, 9_000, reason="Personal")
        self.assertEqual(ApprovedExpense.objects.count(), 1)

    def test_rejection_and_missing_expense(self):
        review = self.review(self.purchase())
        with self.assertRaises(IntegrityError):
            Decision.objects.create(
                review=review, decided_by=self.other, outcome=Outcome.REJECT
            )
        with self.assertRaises(IntegrityError):
            Decision.objects.create(
                review=review,
                decided_by=self.other,
                outcome=Outcome.APPROVE,
                event_available_cents=0,
                fund_available_cents=0,
            )
        Decision.objects.create(
            review=review, decided_by=self.other, outcome=Outcome.REJECT, reason="Personal"
        )
        self.assertFalse(ApprovedExpense.objects.exists())

    def test_reduced_payment_and_failed_allocation_rollback(self):
        kits = self.approve(
            self.review(self.purchase(images=(None, None))), 9_000, reason="Personal items"
        )
        guides = self.approve(self.review(self.purchase(4_000, purpose="Printing")), 4_000)
        group = self.draft(kits, guides)
        group.status = PaymentStatus.HELD
        group.confirmed_total_cents = 12_500
        group.save()
        for total, amounts, reason in (
            (12_400, [8_500, 4_000], "Delivery"),
            (12_500, [8_500, 4_000], ""),
            (13_001, [9_001, 4_000], ""),
            (4_000, [None, 4_000], "Pending"),
            (3_999, [-1, 4_000], "Delivery"),
        ):
            with self.assertRaises(IntegrityError):
                self.settle(group, total, amounts, reason=reason)
            group.refresh_from_db()
            self.assertEqual(group.status, PaymentStatus.HELD)
            self.assertEqual(group.items.filter(actual_cents=None).count(), 2)
            self.assertFalse(group.events.exists())
        self.settle(group, 12_500, [8_500, 4_000], reason="Delivery")
        totals = group.items.aggregate(
            requested=Sum("expense__decision__review__revision__requested_cents"),
            approved=Sum("expense__approved_cents"),
            actual=Sum("actual_cents"),
        )
        self.assertEqual(totals, dict(requested=14_000, approved=13_000, actual=12_500))
        with self.assertRaises(IntegrityError):
            self.settle(group, 12_500, [8_500, 4_000], reason="Delivery")
        self.assertEqual(group.events.count(), 1)

    def test_payee_cancellation_regroup_and_final_zero(self):
        expense = self.approve(self.review(self.purchase()), 10_000)
        with self.assertRaises(IntegrityError):
            self.draft(expense, payee=self.other)
        group = self.draft(expense)
        with self.assertRaises(IntegrityError):
            self.draft(expense)
        with self.assertRaises(IntegrityError):
            group.items.update(released_at=timezone.now())
        with transaction.atomic():
            group.items.update(released_at=timezone.now())
            group.status = PaymentStatus.CANCELLED
            group.save()
        replacement = self.draft(expense)
        with self.assertRaises(IntegrityError):
            self.settle(replacement, 0, [0], reason="Final refusal", evidence="")
        self.settle(replacement, 0, [0], reason="Final refusal")
        self.assertIsNone(group.items.get().actual_cents)
        self.assertEqual(replacement.items.get().actual_cents, 0)
        with self.assertRaises(IntegrityError):
            replacement.items.update(released_at=timezone.now())

    def test_cheque_reference_and_full_payment(self):
        expenses = [
            self.approve(self.review(self.purchase(cents)), cents) for cents in (4160, 21248)
        ]
        with self.assertRaises(IntegrityError):
            self.draft(*expenses, method=Method.OTHER)
        group = self.draft(*expenses, method=Method.CHEQUE)
        group.status = PaymentStatus.SUBMITTED
        with self.assertRaises(IntegrityError):
            group.save()
        group.requisition_number = "CR-2026-07"
        group.save()
        with self.assertRaises(IntegrityError):
            self.settle(group, 25_408, [4_160, 21_248])
        group.refresh_from_db()
        extra = self.approve(self.review(self.purchase()), 10_000)
        with self.assertRaises(IntegrityError):
            self.draft(extra, method=Method.CHEQUE, requisition_number="cr-2026-07")
        PaymentEvent.objects.create(
            group=group, actor=self.other, status=PaymentStatus.RECEIVED
        )
        group.status = PaymentStatus.RECEIVED
        group.save()
        self.settle(group, 25_408, [4_160, 21_248])
        self.assertEqual(group.items.aggregate(total=Sum("actual_cents"))["total"], 25_408)

    def test_financial_writes_disabled(self):
        for role in ("reader", "app"):
            with connect_as(role) as db:
                db.execute("SET default_transaction_read_only = off")
                for table in (
                    "review",
                    "decision",
                    "approvedexpense",
                    "paymentgroup",
                    "groupitem",
                    "paymentevent",
                ):
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        db.execute(f"INSERT INTO ledger_{table} DEFAULT VALUES")

    def test_concurrent_approval_grouping_and_closure(self):
        def race(write):
            start = Barrier(2, timeout=10)

            def attempt():
                try:
                    start.wait()
                    write()
                    return "committed"
                except IntegrityError:
                    return "denied"
                finally:
                    connections.close_all()

            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(attempt) for _ in range(2)]
                self.assertCountEqual(
                    [f.result(timeout=15) for f in futures], ["committed", "denied"]
                )

        review_id = self.review(self.purchase()).pk
        race(lambda: self.approve(Review.objects.get(pk=review_id), 10_000))
        race(lambda: self.draft(ApprovedExpense.objects.get()))
        race(lambda: self.settle(PaymentGroup.objects.get(), 10_000, [10_000]))
        self.assertEqual(PaymentEvent.objects.filter(status=PaymentStatus.CLOSED).count(), 1)
        self.assertEqual(GroupItem.objects.get().actual_cents, 10_000)

    def test_signed_balance_snapshots(self):
        review = self.review(self.purchase())
        for field in ("event_available_cents", "fund_available_cents"):
            for invalid in (12.99, Decimal("-0.25"), "1.20", True, False):
                with (
                    self.subTest(field=field, invalid=invalid),
                    transaction.atomic(),
                    self.assertRaises(ValidationError),
                ):
                    self.approve(
                        review, 10_000, overrun_reason="Extra attendees", **{field: invalid}
                    )
        self.assertFalse(Decision.objects.exists())
        self.approve(
            review,
            10_000,
            event_available_cents=-125,
            fund_available_cents=-250,
            overrun_reason="Extra attendees",
        )
        decision = Decision.objects.get()
        self.assertEqual(
            (decision.event_available_cents, decision.fund_available_cents), (-125, -250)
        )
        with self.assertRaises(ValidationError):
            Decision.objects.update(fund_available_cents=True)

    def test_duplicate_closure_in_one_transaction_rolls_back(self):
        group = self.draft(self.approve(self.review(self.purchase()), 10_000))
        for _ in range(2):
            PaymentEvent.objects.create(
                group=group, actor=self.other, status=PaymentStatus.HELD
            )
        with self.assertRaises(IntegrityError) as caught, transaction.atomic():
            PaymentEvent.objects.create(
                group=group,
                actor=self.other,
                status=PaymentStatus.CLOSED,
                evidence_reference="First confirmation",
            )
            self.settle(group, 10_000, [10_000])
        self.assertEqual(
            caught.exception.__cause__.diag.constraint_name, "one_closure_per_group"
        )
        group.refresh_from_db()
        self.assertEqual(group.status, PaymentStatus.DRAFT)
        self.assertIsNone(group.confirmed_total_cents)
        self.assertIsNone(group.completed_at)
        self.assertIsNone(group.items.get().actual_cents)
        self.assertEqual(group.events.count(), 2)
        self.settle(group, 10_000, [10_000])
        self.assertEqual(group.events.filter(status=PaymentStatus.CLOSED).count(), 1)
        self.assertEqual(group.items.get().actual_cents, 10_000)
