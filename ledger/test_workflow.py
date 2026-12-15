import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.db import DatabaseError, connection, connections, transaction
from django.utils import timezone

from accounts.models import User
from accounts.test_rehash import web_connection

from .models import (
    ApprovedExpense,
    AuditEvent,
    Category,
    Decision,
    EventBudget,
    FundingSource,
    Review,
    ReviewFlag,
    Revision,
    RoleGrant,
)
from .submission import Conflict
from .test_evidence import picture
from .test_member import MemberCase


def action(user, row, op, review=None, **data):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT finance_action(%s,%s,%s,%s,%s,%s)",
            [user.pk, row.request_id, row.pk, review, op, json.dumps(data)],
        )
        return cursor.fetchone()[0]


def race(*calls):
    start = Barrier(len(calls))

    def run(call):
        try:
            with web_connection():
                start.wait(timeout=8)
                return call()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(run, calls))


class Workflow(MemberCase):
    def setUp(self):
        super().setUp()
        self.vp = User.objects.create_user("sage")
        for user, role in [(self.other, "finance"), (self.vp, "vp")]:
            RoleGrant.objects.create(account=user, role=role, granted_by=self.owner)
        self.category = Category.objects.create(name="Materials")
        self.send(uploads=[picture()])
        self.row = Revision.objects.get()
        self.details = dict(
            checked=True,
            merchant="Paper Shop",
            date="2026-11-12",
            total=4160,
            subtotal=4000,
            tax=160,
            category=self.category.pk,
            note="Finance only",
        )
        self.approval = dict(
            amount=4160, event_left=50000, fund_left=250000, fund=self.event.default_fund_id
        )

    def ready(self, row):
        self.assertEqual(action(self.vp, row, "forward", **self.details), "ok")
        return Review.objects.get(revision=row).pk

    def test_independent_vp_duplicate_and_atomic_failure(self):
        with web_connection():
            rid = self.ready(self.row)

            def approve():
                return action(self.vp, self.row, "approve", rid, **self.approval)

            self.assertEqual(
                action(self.other, self.row, "approve", rid, **self.approval), "denied"
            )
            with self.assertRaises(DatabaseError), transaction.atomic():
                self.assertEqual(approve(), "ok")
                with connection.cursor() as c:
                    c.execute("SELECT 1/0")
            self.assertFalse(Decision.objects.exists())
            self.assertFalse(ApprovedExpense.objects.exists())
            self.assertEqual(AuditEvent.objects.filter(action="status").count(), 1)
            self.assertEqual(approve(), "ok")
            self.assertEqual(approve(), "stale")
            self.assertEqual(ApprovedExpense.objects.get().approved_cents, 4160)
            self.assertEqual(
                list(
                    AuditEvent.objects.filter(action="status")
                    .order_by("id")
                    .values_list("target_type", flat=True)
                ),
                ["review", "decision"],
            )

    def test_role_self_and_wrong_revision(self):
        RoleGrant.objects.create(account=self.owner, role="vp", granted_by=self.other)
        self.assertEqual(action(self.owner, self.row, "forward", **self.details), "denied")
        rid = self.ready(self.row)
        self.assertEqual(
            action(self.owner, self.row, "approve", rid, **self.approval), "denied"
        )
        self.assertEqual(
            action(self.vp, self.row, "approve", rid + 1, **self.approval), "stale"
        )
        self.vp.grants.update(
            granted_at=timezone.now() - timedelta(days=1), expires_at=timezone.now()
        )
        self.assertEqual(action(self.vp, self.row, "approve", rid, **self.approval), "denied")
        self.vp.grants.update(expires_at=None, revoked_by=self.owner, revoked_at=timezone.now())
        self.assertEqual(action(self.vp, self.row, "approve", rid, **self.approval), "denied")
        self.assertFalse(Decision.objects.exists())

    def test_reject_reopen_correction_and_stale_approval_race(self):
        rid = self.ready(self.row)
        self.assertEqual(action(self.vp, self.row, "reject", rid), "reason")
        self.assertEqual(action(self.vp, self.row, "reject", rid, reason="Outside event"), "ok")
        self.assertEqual(action(self.other, self.row, "reopen", rid, reason="Retry"), "denied")
        self.assertEqual(action(self.vp, self.row, "reopen", rid), "reason")
        self.assertEqual(action(self.vp, self.row, "reopen", rid, reason="Add detail"), "ok")
        result = race(
            lambda: self.send(self.row, uploads=[picture()], key=uuid.uuid4())[1],
            lambda: action(self.vp, self.row, "approve", rid, **self.approval),
        )
        self.assertEqual(result, [True, "stale"])
        self.assertEqual(Decision.objects.get().reason, "Outside event")
        latest = Revision.objects.get(number=2)
        self.assertEqual(action(self.vp, latest, "approve", rid, **self.approval), "stale")
        self.assertEqual(action(self.vp, self.row, "forward", **self.details), "stale")
        new = self.ready(latest)
        self.assertEqual(action(self.vp, latest, "approve", new, **self.approval), "ok")
        with self.assertRaises(Conflict):
            self.send(self.row, uploads=[picture()], key=uuid.uuid4())

    def simultaneous(self, same_event):
        rid = self.ready(self.row)
        second = self.event
        if not same_event:
            second = EventBudget.objects.create(
                name="Another",
                term=self.event.term,
                default_fund=self.event.default_fund,
                limit_cents=50000,
            )
        else:
            # Different source, same event. Use a different claimant to isolate locking.
            self.owner = User.objects.create_user("third")
        self.data["event"] = second
        self.send(uploads=[picture("JPEG")], key=uuid.uuid4())
        other = Revision.objects.exclude(pk=self.row.pk).get()
        rid2 = self.ready(other)
        extra = self.approval.copy()
        if same_event:
            extra["fund"] = FundingSource.objects.create(
                name="Extra", term=second.term, opening_cents=250000
            ).pk
        results = race(
            lambda: action(self.vp, self.row, "approve", rid, **self.approval),
            lambda: action(self.vp, other, "approve", rid2, **extra),
        )
        self.assertCountEqual(results, ["ok", "balance"])
        self.assertEqual(ApprovedExpense.objects.count(), 1)

    def test_shared_event(self):
        self.simultaneous(True)

    def test_shared_fund(self):
        self.simultaneous(False)

    def test_new_similarity_blocks_old_confirmation(self):
        rid = self.ready(self.row)
        self.send(uploads=[picture()], key=uuid.uuid4())
        self.assertEqual(action(self.vp, self.row, "approve", rid, **self.approval), "warnings")
        self.assertFalse(ReviewFlag.objects.exists())

    def test_http_return_correction_flags_and_partial_overrun(self):
        url = f"/finance/requests/{self.row.request_id}/"
        self.event.limit_cents = 3000
        self.event.save()
        with web_connection():
            self.client.force_login(self.other)

            def post(op, **fields):
                return self.client.post(
                    url, dict(op=op, ticket=self.client.get(url).context["ticket"], **fields)
                )

            self.assertEqual(post("return").status_code, 400)
            self.assertEqual(
                post("return", **{"message-reason": "Replace image 1"}).status_code, 302
            )
            self.client.force_login(self.owner)
            detail = f"/purchases/{self.row.request_id}/"
            self.assertContains(self.client.get(detail), "Replace image 1")
            self.send(self.row, uploads=[picture("JPEG")], key=uuid.uuid4())
            self.client.force_login(self.other)
            values = self.details | dict(subtotal="39", tax="1.00", total="40.10")
            reply = post("forward", **values)
            self.assertContains(reply, "Receipt and request differ", status_code=400)
            self.assertContains(reply, "Subtotal plus tax differs", status_code=400)
            second = self.client.post(
                url,
                dict(
                    op="forward",
                    ticket=reply.context["ticket"],
                    resolution="Checked both totals",
                    **values,
                ),
            )
            self.assertEqual(second.status_code, 302)
            self.assertEqual(ReviewFlag.objects.filter(resolved_by=self.other).count(), 2)
            self.assertEqual(post("approve").status_code, 403)
            self.client.force_login(self.vp)
            form = dict(amount="38", fund=self.event.default_fund_id, checked=True)
            self.assertContains(
                post("approve", **form), "Explain the reduction", status_code=400
            )
            form["reason"] = "Personal items excluded"
            self.assertContains(
                post("approve", **form), "exceeds the available", status_code=400
            )
            form["overrun"] = "Internal reserve"
            self.assertEqual(post("approve", **form).status_code, 302)
            self.assertEqual(ApprovedExpense.objects.get().approved_cents, 3800)
            self.assertEqual(Decision.objects.get().event_available_cents, 3000)
            self.assertContains(self.client.get(url), "Internal reserve")
            self.assertContains(self.client.get("/finance/log/"), "$38.00")
            self.assertContains(self.client.get("/finance/budgets/"), "-$8.00")
            self.client.force_login(self.owner)
            member = self.client.get(detail)
            for text in (
                "Replace image 1",
                "$38.00",
                "Personal items excluded",
                "payment pending",
            ):
                self.assertContains(member, text)
            for text in ("Finance only", "Checked both totals", "Internal reserve"):
                self.assertNotContains(member, text)

    def test_http_stale_balance_and_unreadable_receipt(self):
        from .storage import private_path

        self.ready(self.row)
        url = f"/finance/requests/{self.row.request_id}/"
        self.client.force_login(self.vp)
        data = dict(
            op="approve",
            amount="41.60",
            fund=self.event.default_fund_id,
            checked=True,
            ticket=self.client.get(url).context["ticket"],
        )
        self.event.limit_cents = 40000
        self.event.save()
        self.assertContains(self.client.post(url, data), "Balances changed", status_code=400)
        self.assertEqual(self.client.post(url, data | dict(ticket="bad")).status_code, 409)
        data["ticket"] = self.client.get(url).context["ticket"]
        private_path(self.row.images.get().file.storage_key).write_bytes(b"damaged")
        self.assertContains(self.client.post(url, data), "missing or damaged", status_code=400)
        self.assertFalse(Decision.objects.exists())
        self.assertEqual(
            self.client.post(
                url,
                dict(
                    ticket=data["ticket"], op="return", **{"message-reason": "Replace image 1"}
                ),
            ).status_code,
            302,
        )
        self.assertEqual(Decision.objects.get().outcome, "return")

    def test_vp_catalog_and_stale_edit(self):
        root = "/finance/budgets/"
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(root + "event/", {}).status_code, 403)
        self.client.force_login(self.vp)
        with web_connection():

            def save(path, **fields):
                url = root + path
                data = dict(
                    ticket=self.client.get(url).context["ticket"], reason="New term", **fields
                )
                return self.client.post(url, data)

            fields = dict(name="Arts", term="Spring", amount="100.25", active=True)
            self.assertEqual(save("fund/", **fields).status_code, 302)
            fund = FundingSource.objects.get(term="Spring")
            self.assertEqual(
                save("event/", fund=self.event.default_fund_id, **fields).status_code, 400
            )
            self.assertEqual(save("event/", fund=fund.pk, **fields).status_code, 302)
            event = EventBudget.objects.get(term="Spring")
            self.assertEqual(event.limit_cents, 10025)
            self.assertEqual(save(f"fund/{fund.pk}/", amount="99").status_code, 400)
            path = f"event/{event.pk}/"
            ticket = self.client.get(root + path).context["ticket"]
            self.assertEqual(save(path, amount="98", fund=fund.pk).status_code, 302)
            self.assertEqual(
                self.client.post(root + path, dict(ticket=ticket)).status_code, 409
            )
            self.assertEqual(save(f"fund/{fund.pk}/", amount="99").status_code, 302)
            self.assertEqual(save("category/", name="Food", active=True).status_code, 302)
            self.assertEqual(save("category/", name="food", active=True).status_code, 400)
            self.assertEqual(save(f"category/{self.category.pk}/").status_code, 302)
            self.category.refresh_from_db()
            self.assertFalse(self.category.active)
            self.assertEqual(AuditEvent.objects.filter(action="catalog").count(), 6)

    def test_two_approvers_one_expense_and_audit(self):
        rid = self.ready(self.row)
        another = User.objects.create_user("alternate")
        RoleGrant.objects.create(account=another, role="vp", granted_by=self.owner)
        results = race(
            lambda: action(self.vp, self.row, "approve", rid, **self.approval),
            lambda: action(another, self.row, "approve", rid, **self.approval),
        )
        self.assertCountEqual(results, ["ok", "stale"])
        self.assertEqual(ApprovedExpense.objects.count(), 1)
        self.assertEqual(Decision.objects.count(), 1)
        self.assertEqual(AuditEvent.objects.filter(target_type="decision").count(), 1)

    def test_late_warning_resolution_is_required_and_private(self):
        self.ready(self.row)
        self.send(uploads=[picture()], key=uuid.uuid4())
        url = f"/finance/requests/{self.row.request_id}/"
        self.client.force_login(self.vp)
        response = self.client.get(url)
        self.assertContains(response, "Image matches another purchase")
        data = dict(
            ticket=response.context["ticket"],
            op="approve",
            checked=True,
            amount="41.60",
            fund=self.event.default_fund_id,
        )
        self.assertEqual(self.client.post(url, data).status_code, 400)
        self.assertEqual(
            self.client.post(url, data | dict(resolution="Separate purchases")).status_code, 302
        )
        self.assertEqual(ReviewFlag.objects.filter(resolved_by=self.vp).count(), 2)
        self.client.force_login(self.owner)
        self.assertNotContains(
            self.client.get(f"/purchases/{self.row.request_id}/"), "Separate purchases"
        )

    def test_cumulative_limit_and_budget_decrease_roll_back(self):
        from django.db import DataError

        limit = 2**63 - 1
        self.event.limit_cents = limit
        self.event.save()
        fund = self.event.default_fund
        fund.opening_cents = limit
        fund.save()
        for n, amount in enumerate([limit, 2, limit]):
            row = self.purchase(amount)
            fields = self.details | dict(total=amount, subtotal=amount, tax=0)
            if n == 2:
                fields.update(
                    warnings=["Similar purchase for this event"], resolution="Checked"
                )
            self.assertEqual(action(self.vp, row, "forward", **fields), "ok")
            left = [limit, 0, -2][n]
            args = dict(
                amount=amount, fund=fund.pk, event_left=left, fund_left=left, overrun="Approved"
            )
            rid = row.review_set.get().pk
            if n < 2:
                self.assertEqual(action(self.vp, row, "approve", rid, **args), "ok")
            else:
                with self.assertRaises(DataError):
                    action(self.vp, row, "approve", rid, **args)
        self.assertEqual(ApprovedExpense.objects.count(), 2)
        self.client.force_login(self.vp)
        for kind, item in [("event", self.event), ("fund", fund)]:
            url = f"/finance/budgets/{kind}/{item.pk}/"
            response = self.client.post(
                url,
                dict(
                    ticket=self.client.get(url).context["ticket"],
                    amount="0",
                    fund=fund.pk,
                    active=True,
                    reason="Test limit",
                ),
            )
            self.assertContains(response, "supported balance range", status_code=400)
        self.assertFalse(AuditEvent.objects.filter(action="catalog").exists())
