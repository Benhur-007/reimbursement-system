import csv
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.template import Template
from django.test import Client, TransactionTestCase
from django.utils import timezone

from accounts.access import change_role
from accounts.models import User
from accounts.test_rehash import web_connection

from . import reports, test_finance, test_payments
from .finance import balances
from .models import ApprovedExpense, FundingSource, GroupItem, RoleGrant
from .reports import Totals, safe_text

SCREEN = "/finance/reports/"
CSV = "/finance/reports.csv"


class Reports(TransactionTestCase):
    def setUp(self):
        self.case = test_payments.Payments()
        self.case.setUp()
        self.client.force_login(self.case.other)

    def download(self, **filters):
        response = self.client.get(CSV, filters)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        return list(csv.DictReader(response.content.decode().splitlines()))

    def test_reconcile(self):
        c = self.case
        c.draft("e_transfer")
        c.submit()
        with web_connection():
            self.assertEqual(
                c.step("close", total=12400, items=c.items, confirmed=True, evidence="Proof"),
                -4,
            )
            self.assertEqual(
                self.client.get(SCREEN).context["total"],
                Totals(2, 14000, 13000, 13000, 0, 1000, 0),
            )
            self.assertGreater(
                c.step("close", total=12500, items=c.items, confirmed=True, evidence="Proof"), 0
            )
            filters = dict(
                category=c.category.pk, event=c.event.pk, fund=c.event.default_fund_id
            )
            data = self.client.get(SCREEN, filters).context
            expected = Totals(2, 14000, 13000, 0, 12500, 1000, 500)
            self.assertEqual(data["total"], expected)
            for _, groups in data["breakdowns"]:
                self.assertEqual([t for _, t in groups], [expected])
            rows = self.download(**filters)
            for name in ["Requested", "Approved", "Reserved", "Reimbursed"]:
                cents = sum(Decimal(r[name + " CAD"]) * 100 for r in rows)
                self.assertEqual(
                    cents, getattr(expected, "paid" if name == "Reimbursed" else name.lower())
                )
            self.assertEqual(balances()["event", c.event.pk], [50000, 0, 12500, 37500])
            self.assertEqual(
                balances()["fund", c.event.default_fund_id], [250000, 0, 12500, 237500]
            )
            self.assertEqual(self.client.get("/finance/log/").context["actual"], "125.00")

    def test_changed_default_does_not_move_reservations(self):
        c = self.case
        original = c.event.default_fund
        c.event.default_fund = FundingSource.objects.create(
            name="Outreach", term=c.event.term, opening_cents=30000
        )
        c.event.save()
        c.expense(890, 890)
        self.assertEqual(
            self.client.get(SCREEN, {"fund": original.pk}).context["total"].reserved, 13000
        )
        rows = self.download(fund=c.event.default_fund_id)
        self.assertEqual([row["Reserved CAD"] for row in rows], ["8.90"])
        self.assertEqual(balances()["fund", original.pk][-1], 237000)
        self.assertEqual(balances()["fund", c.event.default_fund_id][-1], 29110)
        self.assertEqual(balances()["event", c.event.pk][-1], 36110)

    def test_cancel_hold_zero(self):
        c = self.case
        c.draft()
        c.step("cancel", reason="Wrong method")
        self.assertEqual([r["Payment"] for r in self.download(state="unassigned")], ["", ""])
        versions = dict(GroupItem.objects.values_list("expense_id", "pk"))
        test_payments.record(
            c.other, None, None, "draft", method="e_transfer", expenses=versions
        )
        c.submit()
        c.step("hold", total=12500, reason="Unknown")
        self.assertEqual(
            [r["Reimbursed CAD"] for r in self.download(state="on_hold")], ["", ""]
        )
        self.assertEqual(self.client.get(SCREEN).context["total"].reserved, 13000)
        self.assertEqual(self.download(basis="completed"), [])
        c.step(
            "close",
            total=0,
            items={pk: dict(amount=0, reason="Refused") for pk in versions},
            confirmed=True,
            reason="Final",
            evidence="Decision",
        )
        self.assertEqual(
            [r["Reimbursed CAD"] for r in self.download(state="zero")], ["0.00", "0.00"]
        )
        self.assertEqual(
            self.client.get(SCREEN).context["total"], Totals(2, 14000, 13000, 0, 0, 1000, 13000)
        )

    def test_full_and_vancouver_midnight(self):
        c = self.case
        items = [c.expense(n, n) for n in (4160, 21248)]
        ApprovedExpense.objects.filter(pk__in=[e.pk for e in items]).update(
            approved_at=timezone.make_aware(datetime(2026, 11, 30, 23, 59, 59))
        )
        group = test_finance.FinancialTests.draft(c, *items)
        midnight = timezone.make_aware(datetime(2026, 12, 1))
        with patch.object(timezone, "now", return_value=midnight):
            test_finance.FinancialTests.settle(c, group, 25408, [4160, 21248])
        filters = dict(start="2026-11-30", end="2026-11-30", state="full")
        self.assertEqual(self.download(basis="completed", **filters), [])
        ctx = self.client.get(SCREEN, dict(basis="approved_on", **filters)).context
        self.assertEqual(ctx["total"], Totals(2, 25408, 25408, 0, 25408))
        self.assertEqual([m.reserved for _, m in ctx["activity"]], [0, 25408])
        self.assertEqual(
            [r["Reimbursed CAD"] for r in self.download(basis="completed")], ["212.48", "41.60"]
        )

    def test_revisions_and_privacy(self):
        c = self.case
        old = c.purchase(98765)
        c.purchase(101, request=old.request, images=(None, None))
        rejected = c.purchase(300).request
        rejected.status = "rejected"
        rejected.save()
        c.category.name = '\t ="example",7'
        c.category.save()
        rows = self.download()
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[1]["Revision"], "2")
        self.assertEqual(rows[1]["Requested CAD"], "1.01")
        self.assertEqual(rows[1]["Approved CAD"], "")
        self.assertTrue(rows[-1]["Category"].startswith("'"))
        for secret in [
            "lin@example.test",
            "Paper lantern kits",
            "Club share",
            "Fir Street Stationery",
        ]:
            self.assertNotIn(secret, str(rows))
        for op in "=+-@＝＠":
            self.assertTrue(safe_text("\ufeff\t\r\n " + op + "1").startswith("'"))
        ctx = self.client.get(SCREEN).context
        self.assertEqual(ctx["rejected"], Totals(1, 300))
        self.assertEqual(ctx["total"].internal, 1000)

    def test_authority(self):
        c = self.case
        group = c.draft()
        self.client.force_login(c.owner)
        RoleGrant.objects.create(account=c.owner, role="admin", granted_by=c.other)
        for url in [SCREEN, CSV]:
            self.assertEqual(self.client.get(url, {"state": "draft"}).status_code, 403)
        grant = RoleGrant.objects.create(account=c.owner, role="finance", granted_by=c.other)
        response = self.client.get(SCREEN)
        self.assertContains(response, f"/purchases/{c.a.request_id}/")
        self.assertNotContains(response, f"/finance/payments/{group}/")
        self.assertEqual(len(self.download()), 2)
        for url in [f"/finance/payments/{group}/", f"/finance/requests/{c.a.request_id}/"]:
            self.assertEqual(self.client.get(url).status_code, 404)
        grant.revoked_at = timezone.now()
        grant.revoked_by = c.other
        grant.save()
        for url in [SCREEN, CSV]:
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_filters_and_paging(self):
        for url in [SCREEN, CSV]:
            for query in [
                "?state=no",
                "?event=0",
                "?state=open&state=",
                "?start=oops",
                "?basis=paid",
                "?start=2026-01-02&end=2026-01-01",
                "?page=-1",
                "?unknown=x",
            ]:
                self.assertEqual(self.client.get(url + query).status_code, 400, query)
        for _ in range(500):
            self.case.purchase(123)
        ctx = self.client.get(SCREEN, dict(state="pending", page=20)).context
        self.assertEqual(ctx["total"], Totals(500, 61500))
        self.assertEqual(len(ctx["page"]), 25)
        self.assertEqual(len({row["Request"] for row in self.download(state="pending")}), 500)


class ReportDelivery(TransactionTestCase):
    def setUp(self):
        self.case = test_payments.Payments()
        self.case.setUp()
        self.case.grant.role = "finance"
        self.case.grant.save(update_fields=["role"])
        self.admin = User.objects.create_user("admin")
        RoleGrant.objects.create(account=self.admin, role="admin", granted_by=self.case.owner)
        self.client.force_login(self.case.other)

    def interrupted(self, path, change):
        # Interrupt inside the real template or after the first CSV row is written.
        render = Template._render
        purchases = reports.purchases
        called = []

        def during_render(template, context):
            if template.name == "finance/reports.html":
                called.append(True)
                change()
            return render(template, context)

        def during_export(filters):
            rows = purchases(filters)
            yield next(rows)
            called.append(True)
            change()
            yield from rows

        hook = (
            patch.object(Template, "_render", during_render)
            if path == SCREEN
            else patch.object(reports, "purchases", during_export)
        )
        with web_connection(), hook:
            response = self.client.get(path)
        self.assertEqual(called, [True])
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("Content-Disposition", response)
        self.assertNotIn("text/csv", response["Content-Type"])
        for text in (
            "Lantern Workshop",
            "Student Activities",
            "Requested CAD",
            "40.00",
            f"R-{self.case.b.request_id}",
            "100.00",
            "140.00",
            f"R-{self.case.a.request_id}",
        ):
            self.assertNotIn(text.encode(), response.content)

    def revoke(self):
        change_role(self.admin, revoke_id=self.case.grant.pk, reason="Review ended")

    def test_revoked_while_rendering(self):
        self.interrupted(SCREEN, self.revoke)

    def test_revoked_during_export(self):
        self.interrupted(CSV, self.revoke)

    def test_expiry(self):
        expires = timezone.now() + timedelta(minutes=5)
        RoleGrant.objects.filter(pk=self.case.grant.pk).update(expires_at=expires)
        for path in (SCREEN, CSV):
            with (
                self.subTest(path=path),
                patch.object(
                    timezone, "now", return_value=expires - timedelta(minutes=5)
                ) as clock,
            ):
                self.interrupted(path, lambda: setattr(clock, "return_value", expires))

    def test_sign_out_in_another_tab(self):
        for path in (SCREEN, CSV):
            with self.subTest(path=path):
                self.client.force_login(self.case.other)
                tab = Client()
                tab.cookies.update(self.client.cookies)

                def logout(tab=tab):
                    self.assertEqual(tab.post("/logout/").status_code, 302)
                    tab.force_login(self.case.other)

                self.interrupted(path, logout)

    def test_replacement_grant_only_allows_fresh_requests(self):
        def replace():
            self.revoke()
            change_role(self.admin, account=self.case.other, role="finance", reason="New term")

        for path in (SCREEN, CSV):
            with self.subTest(path=path):
                self.case.grant = RoleGrant.objects.get(
                    account=self.case.other, revoked_at=None
                )
                self.interrupted(path, replace)
                with web_connection():
                    self.assertContains(self.client.get(path), "Lantern Workshop")
