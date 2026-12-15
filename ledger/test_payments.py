import json
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from accounts.test_rehash import web_connection

from . import test_finance
from .finance import balances, call
from .models import (
    AuditEvent,
    Category,
    GroupItem,
    PaymentEvent,
    PaymentGroup,
    RoleGrant,
)
from .scenarios import PurchaseCase
from .test_workflow import action, race


def record(user, group, last, op, **data):
    return call(
        "SELECT record_payment(%s,%s,%s,%s,%s)", [user.pk, group, last, op, json.dumps(data)]
    )


class Payments(PurchaseCase):
    review = test_finance.FinancialTests.review
    approve = test_finance.FinancialTests.approve

    def setUp(self):
        super().setUp()
        self.grant = RoleGrant.objects.create(
            account=self.other, role="vp", granted_by=self.owner
        )
        self.category = Category.objects.create(name="Materials")
        self.a = self.expense(10000, 9000)
        self.b = self.expense(4000, 4000)
        self.items = {
            self.a.pk: dict(amount=8500, reason="External limit"),
            self.b.pk: dict(amount=4000),
        }

    def expense(self, requested, approved):
        return self.approve(
            self.review(self.purchase(requested)),
            approved,
            reason="Club share",
            overrun_reason="Reserve",
        )

    def draft(self, method="cheque", **kwargs):
        return record(
            self.other,
            None,
            None,
            "draft",
            expenses={self.a.pk: 0, self.b.pk: 0},
            method=method,
            **kwargs,
        )

    def step(self, op, **data):
        last = PaymentEvent.objects.latest("id")
        return record(self.other, last.group_id, last.pk, op, **data)

    def submit(self):
        return self.step("submit", reference="CR-1", evidence="Filed")

    def test_cheque_reconciliation_and_failed_transaction(self):
        with web_connection():
            pk = self.draft()
            self.assertGreater(pk, 0)
            self.assertEqual(self.submit(), pk)
            data = dict(total=12500, confirmed=True, items=self.items, evidence="Handoff 8")
            self.assertEqual(self.step("close", **data), -2)
            self.assertEqual(self.step("receive", evidence="Received"), pk)
            self.assertEqual(self.step("close", **(data | dict(total=12400))), -4)
            for bad in [dict(amount=9001), dict(amount=8500), dict(amount=-1)]:
                self.assertEqual(
                    self.step("close", **(data | dict(items=self.items | {self.a.pk: bad}))), -4
                )
            with transaction.atomic():
                self.assertEqual(self.step("close", **data), pk)
                transaction.set_rollback(True)
            self.assertFalse(GroupItem.objects.filter(actual_cents__isnull=False).exists())
            self.assertEqual(balances()["event", self.event.pk], [50000, 13000, 0, 37000])
            self.assertEqual(self.step("close", **data), pk)
            self.assertEqual(self.step("close", **data), -2)
            self.assertEqual(balances()["event", self.event.pk], [50000, 0, 12500, 37500])
            self.assertEqual(balances()["fund", self.event.default_fund_id][-1], 237500)
            self.assertEqual(AuditEvent.objects.filter(target_type="payment_event").count(), 8)

    def test_cancel_hold_stale_regroup_and_final_refusal(self):
        first = self.draft()
        self.assertEqual(self.step("cancel", reason="Wrong method"), first)
        self.assertEqual(self.draft(), -2)
        versions = dict(GroupItem.objects.values_list("expense_id", "pk"))

        def regroup():
            return record(
                self.other,
                None,
                None,
                "draft",
                expenses=versions,
                method="other",
                other="Voucher",
            )

        second = regroup()
        self.assertEqual(self.submit(), second)
        self.assertEqual(self.step("cancel", reason="Uncertain"), -2)
        self.assertEqual(self.step("hold", total=12500, reason="Split unknown"), second)
        self.assertEqual(self.step("cancel", reason="Unknown", stopped=True), -2)
        self.assertEqual(regroup(), -2)
        self.assertEqual(balances()["event", self.event.pk][1], 13000)
        self.assertEqual(
            self.step("cancel", reason="Stopped", stopped=True, evidence="Void 9"), second
        )
        versions = dict(GroupItem.objects.filter(group=second).values_list("expense_id", "pk"))
        third = regroup()
        self.assertEqual(self.submit(), -5)
        self.assertEqual(self.step("submit", reference="CR-2", evidence="Filed"), third)
        self.assertEqual(self.step("hold", reason="Refusal"), third)
        items = {pk: dict(amount=0, reason="Refused") for pk in versions}
        self.assertEqual(
            self.step(
                "close",
                total=0,
                confirmed=True,
                evidence="Refusal 8",
                reason="Final",
                items=items,
            ),
            third,
        )
        self.assertEqual(GroupItem.objects.filter(released_at__isnull=False).count(), 4)
        self.assertEqual(balances()["event", self.event.pk][-1], 50000)
        self.assertEqual(regroup(), -2)

    def test_concurrent_group_and_close(self):
        results = race(lambda: self.draft("e_transfer"), lambda: self.draft("e_transfer"))
        self.assertIn(-2, results)
        pk = PaymentGroup.objects.get().pk
        self.submit()
        last = PaymentEvent.objects.latest("id").pk

        def close():
            return record(
                self.other,
                pk,
                last,
                "close",
                items=self.items,
                total=12500,
                confirmed=True,
                evidence="Receipt",
            )

        self.assertCountEqual(race(close, close), [pk, -2])
        self.assertEqual(PaymentEvent.objects.filter(status="closed").count(), 1)

    def test_authority_and_payee(self):
        RoleGrant.objects.create(account=self.owner, role="finance", granted_by=self.other)
        self.assertEqual(
            record(self.owner, None, None, "draft", method="cheque", expenses={self.a.pk: 0}),
            -1,
        )
        self.draft()
        self.grant.granted_at = timezone.now() - timedelta(days=1)
        self.grant.expires_at = timezone.now()
        self.grant.save()
        self.assertEqual(self.submit(), -1)
        self.grant.expires_at = None
        self.grant.revoked_by = self.owner
        self.grant.revoked_at = timezone.now()
        self.grant.save()
        self.assertEqual(self.submit(), -1)

    def test_settlement_races_approval_and_budget_edit(self):
        row = self.purchase(2000)
        self.assertEqual(
            action(
                self.other,
                row,
                "forward",
                merchant="Shop",
                date="2026-04-05",
                category=self.category.pk,
                checked=True,
                total=2000,
                subtotal=2000,
                tax=0,
            ),
            "ok",
        )
        rid = row.review_set.get().pk
        original = self.event.__class__.objects.values().get()
        pk = self.draft("e_transfer")
        self.submit()
        results = race(
            lambda: self.step(
                "close", items=self.items, total=12500, confirmed=True, evidence="Receipt"
            ),
            lambda: action(
                self.other,
                row,
                "approve",
                rid,
                amount=2000,
                fund=self.event.default_fund_id,
                event_left=37000,
                fund_left=237000,
            ),
            lambda: call(
                "SELECT finance_catalog(%s,'event',%s,%s,%s)",
                [
                    self.other.pk,
                    self.event.pk,
                    json.dumps(original),
                    json.dumps(
                        dict(
                            name=self.event.name,
                            term=self.event.term,
                            active=True,
                            amount=60000,
                            fund=self.event.default_fund_id,
                        )
                    ),
                ],
            ),
        )
        self.assertEqual(results[0], pk)
        self.assertIn(results[1], ["ok", "balance"])
        self.assertEqual(results[2], "ok")
        self.assertEqual(
            balances()["event", self.event.pk][-1], 47500 - (2000 if results[1] == "ok" else 0)
        )

    def test_oversized_draft(self):
        huge = self.expense(2**63 - 1, 2**63 - 1)
        self.assertEqual(
            record(
                self.other,
                None,
                None,
                "draft",
                method="cheque",
                expenses={huge.pk: 0, self.a.pk: 0},
            ),
            -3,
        )
        self.assertFalse(PaymentGroup.objects.exists())
