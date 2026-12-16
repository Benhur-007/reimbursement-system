import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from time import monotonic, sleep

from django.db import IntegrityError, connection, transaction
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
from .test_permissions import connect_as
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

    def test_http_full_transfer_and_history(self):
        a = self.expense(4160, 4160)
        b = self.expense(21248, 21248)
        with web_connection():
            self.client.force_login(self.other)
            root = "/finance/payments/"
            ticket = self.client.get(root).context["batches"][0]["ticket"]
            draft = dict(
                ticket=ticket, expense=[a.pk, b.pk], **{f"{self.owner.pk}-method": "e_transfer"}
            )
            response = self.client.post(root, draft)
            self.assertEqual(response.status_code, 302)
            url = response.url
            self.assertEqual(self.client.post(root, draft).status_code, 409)

            def step(op, **data):
                page = self.client.get(url)
                return self.client.post(
                    url,
                    dict(
                        op=op,
                        ticket=page.context["ticket"],
                        **{f"{op}-{k}": v for k, v in data.items()},
                    ),
                )

            self.assertEqual(
                step("submit", reference="ET-1", evidence="Filed").status_code, 302
            )
            self.assertEqual(
                step("hold", reason="Unknown split", reported="254.08").status_code, 302
            )
            self.assertContains(self.client.get(url), "Reported · $254.08")
            self.assertEqual(step("resume", evidence="Verified split").status_code, 302)
            values = {f"paid{a.pk}": "41.60", f"paid{b.pk}": "212.48"}
            self.assertContains(
                step("close", total="254", confirmed=True, evidence="Confirmed", **values),
                "Allocated",
                status_code=400,
            )
            self.assertEqual(
                step(
                    "close", total="254.08", confirmed=True, evidence="Confirmed", **values
                ).status_code,
                302,
            )
            self.assertContains(self.client.get(url), "$254.08")
            self.assertContains(self.client.get("/finance/log/"), "$254.08")
            self.client.force_login(self.owner)
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertContains(self.client.get(f"/purchases/{a.request_id}/"), "Paid in full")

    def test_mixed_payees_and_stale_or_revoked_confirmation(self):
        from accounts.models import User

        previous = self.owner
        self.owner = User.objects.create_user("other-payee", email="other@example.test")
        different = self.expense(6000, 6000)
        self.owner = previous
        self.assertEqual(
            record(
                self.other,
                None,
                None,
                "draft",
                expenses={self.a.pk: 0, different.pk: 0},
                method="cheque",
            ),
            -2,
        )
        self.assertFalse(PaymentGroup.objects.exists())
        pk = self.draft("e_transfer")
        self.submit()
        last = PaymentEvent.objects.latest("id").pk
        self.step("hold", reason="Bank delay")
        self.assertEqual(self.step("resume", evidence="Confirmed"), pk)
        self.assertEqual(
            record(
                self.other,
                pk,
                last,
                "close",
                total=12500,
                items=self.items,
                evidence="Old confirmation",
                confirmed=True,
            ),
            -2,
        )
        self.grant.revoked_at = timezone.now()
        self.grant.revoked_by = self.owner
        self.grant.save()
        self.assertEqual(
            self.step(
                "close",
                total=12500,
                items=self.items,
                evidence="New confirmation",
                confirmed=True,
            ),
            -1,
        )
        self.assertFalse(GroupItem.objects.filter(actual_cents__isnull=False).exists())

    def test_member_hold_and_zero_are_distinct(self):
        self.draft("e_transfer")
        self.submit()
        self.step("hold", reason="Private investigation")
        self.client.force_login(self.owner)
        url = f"/purchases/{self.a.request_id}/"
        self.assertContains(self.client.get("/account/"), "Payment on hold")
        self.assertNotContains(self.client.get(url), "Private investigation")
        self.assertNotContains(self.client.get(url), "$0.00")
        parts = {e.pk: dict(amount=0, reason="Issuer declined") for e in (self.a, self.b)}
        self.step(
            "close",
            confirmed=True,
            total=0,
            items=parts,
            reason="Final refusal",
            evidence="Case 42",
        )
        response = self.client.get(url)
        for value in ["Closed unpaid", "Issuer declined", "$0.00"]:
            self.assertContains(response, value)
        self.assertNotContains(response, "Case 42")

    def blocked_submission(self, expires=False):
        group = self.draft()
        last = PaymentEvent.objects.get().pk
        with connect_as("app") as app, ThreadPoolExecutor(max_workers=1) as worker:
            if expires:
                self.grant.expires_at = timezone.now() + timedelta(seconds=1)
                self.grant.save()
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(363,hashtext('chequecr-1'))")
                future = worker.submit(
                    app.execute,
                    "SELECT record_payment(%s,%s,%s,'submit',%s)",
                    [
                        self.other.pk,
                        group,
                        last,
                        json.dumps(dict(reference="CR-1", evidence="Filed")),
                    ],
                )
                deadline = monotonic() + 5
                while True:
                    cursor.execute(
                        "SELECT pg_backend_pid()=ANY(pg_blocking_pids(%s)),clock_timestamp()",
                        [app.info.backend_pid],
                    )
                    blocked, stamp = cursor.fetchone()
                    if blocked and (not expires or stamp >= self.grant.expires_at):
                        break
                    self.assertLess(
                        monotonic(), deadline, "Submission did not wait on the reference"
                    )
                    sleep(0.01)
            return future.result(timeout=5).fetchone()[0], stamp

    def test_expiry_while_waiting_for_reference(self):
        result, _ = self.blocked_submission(expires=True)
        self.assertEqual(result, -1)
        group = PaymentGroup.objects.get()
        self.assertEqual(group.status, "draft")
        self.assertIsNone(group.requisition_number)
        self.assertEqual(group.external_reference, "")
        self.assertEqual(group.events.count(), 1)
        self.assertEqual(AuditEvent.objects.filter(target_type="payment_event").count(), 2)

    def test_submission_timestamp_after_reference_wait(self):
        result, stamp = self.blocked_submission()
        event = PaymentEvent.objects.get(status="submitted")
        self.assertEqual(result, event.group_id)
        self.assertGreater(event.occurred_at, stamp)
        self.assertEqual(
            AuditEvent.objects.filter(
                target_type="payment_event", target_id=event.pk, occurred_at=event.occurred_at
            ).count(),
            2,
        )

    def test_full_allocation_rejects_shortfall_reason(self):
        group = self.draft("e_transfer")
        self.submit()
        url = f"/finance/payments/{group}/"
        self.client.force_login(self.other)
        with web_connection():
            data = {
                "ticket": self.client.get(url).context["ticket"],
                "op": "close",
                "close-total": "125",
                "close-evidence": "Confirmation",
                "close-confirmed": "on",
                f"close-paid{self.a.pk}": "85",
                f"close-why{self.a.pk}": "External limit",
                f"close-paid{self.b.pk}": "40",
                f"close-why{self.b.pk}": "Declined",
            }
            response = self.client.post(url, data)
            self.assertContains(response, "Leave the reason blank", status_code=400)
            self.assertTrue(response.context["steps"][0].has_error(f"why{self.b.pk}"))
            self.items[self.b.pk]["reason"] = "Declined"
            self.assertEqual(
                self.step(
                    "close",
                    total=12500,
                    confirmed=True,
                    items=self.items,
                    evidence="Confirmation",
                ),
                -4,
            )
            self.assertFalse(GroupItem.objects.filter(actual_cents__isnull=False).exists())
            self.assertFalse(PaymentEvent.objects.filter(status="closed").exists())
            data[f"close-why{self.b.pk}"] = " "
            self.assertEqual(self.client.post(url, data).status_code, 302)
            self.assertEqual(self.b.groupitem_set.get().shortfall_reason, "")

    def test_table_rejects_shortfall_reason_on_full_allocation(self):
        self.draft()
        with self.assertRaisesMessage(IntegrityError, "Full reimbursement"):
            self.b.groupitem_set.update(actual_cents=4000, shortfall_reason="Declined")
