import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

from django.test import Client, LiveServerTestCase
from playwright.sync_api import sync_playwright

from accounts.models import User

from .browser_checks import inspect_layout
from .models import Category, EventBudget, FundingSource, RoleGrant
from .submission import submit
from .synthetic import receipt
from .test_analysis import SIMULATED
from .test_evidence import picture


class FinanceJourney(LiveServerTestCase):
    def setUp(self):
        super().setUp()
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(
            self.settings(PRIVATE_RECEIPTS=Path(folder), RECEIPT_PROVIDER=SIMULATED)
        )
        member = User.objects.create_user("fern", email="fern@example.test")
        reviewer = User.objects.create_user("rowan")
        vp = User.objects.create_user("sage")
        for account, role in [(vp, "vp"), (reviewer, "finance")]:
            RoleGrant.objects.create(account=account, role=role, granted_by=member)
        category = Category.objects.create(name="Printing")
        fund = FundingSource.objects.create(
            name="Club operations", term="Fall 2026", opening_cents=90000
        )
        event = EventBudget.objects.create(
            name="Winter workshop", term=fund.term, default_fund=fund, limit_cents=3500
        )
        pk, _ = submit(
            member,
            None,
            uuid.uuid4(),
            dict(event=event, amount=4160, purpose="Welcome posters", contact=member.email),
            [],
            [receipt()],
        )
        submit(
            member,
            None,
            uuid.uuid4(),
            dict(event=event, amount=2500, purpose="Volunteer name tags", contact=member.email),
            [],
            [picture("JPEG")],
        )
        cookies = {}
        for user in (member, reviewer, vp):
            client = Client()
            client.force_login(user)
            cookies[user] = [
                dict(name=c.key, value=c.value, url=self.live_server_url)
                for c in client.cookies.values()
            ]
        self.cookies = cookies
        self.pk, self.reviewer, self.member, self.vp = pk, reviewer, member, vp
        self.category = category

    def test_error_descriptions_retry_and_other_tab_logout(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            context = browser.new_context()
            context.set_default_timeout(6000)
            context.add_cookies(self.cookies[self.reviewer])
            page = context.new_page()
            page.goto(f"{self.live_server_url}/finance/requests/{self.pk}/")
            page.locator("[value=forward]").evaluate("button => button.form.noValidate = true")
            page.locator("[value=forward]").click()
            page.locator("#id_total_error").wait_for()
            total = page.locator("#id_total")
            run = page.locator("#analyze")
            apply = page.locator("#apply-draft")

            def check_empty():
                self.assertEqual(total.get_attribute("aria-describedby"), "id_total_error")
                self.assertEqual(page.locator(".suggestion").count(), 0)
                self.assertTrue(apply.is_hidden())

            def success():
                run.click()
                apply.wait_for()
                self.assertEqual(
                    total.get_attribute("aria-describedby").split(),
                    ["id_total_error", "suggestion-total"],
                )

            check_empty()
            success()
            with patch(SIMULATED, side_effect=TimeoutError):
                run.click()
                page.get_by_text("AI timed out", exact=False).wait_for()
            check_empty()
            success()

            prior = context.new_page()
            prior.goto(page.url)
            prior.locator("[data-inspect] button").press("Enter")
            prior.locator("[data-inspect] img").wait_for()
            prior.locator("#analyze").click()
            prior.locator("#apply-draft").wait_for()
            tab = context.new_page()
            tab.goto(self.live_server_url + "/finance/")
            tab.locator(".preferences summary").click()
            started, release = Event(), Event()

            def pending(*args):
                started.set()
                if not release.wait(12):
                    raise TimeoutError
                return {"merchant": "Withheld"}

            with (
                patch(SIMULATED, side_effect=pending),
                page.expect_response("**/suggest/") as response,
            ):
                try:
                    run.click()
                    self.assertTrue(started.wait(5))
                    check_empty()
                    tab.get_by_role("button", name="Sign out").click()
                    tab.wait_for_url("**/login/")
                finally:
                    release.set()
            self.assertEqual(response.value.status, 403)
            prior.get_by_text("Signed out. Sign in again to view receipts.").wait_for()
            prior.locator("#assistance").wait_for(state="hidden")
            self.assertEqual(prior.locator(".suggestion").count(), 0)
            self.assertTrue(prior.locator("#apply-draft").is_hidden())
            page.locator("#assistance").wait_for(state="hidden")
            check_empty()
            browser.close()

    def test_verify_decide_and_track(self):
        cookies, pk, category = self.cookies, self.pk, self.category
        reviewer, member, vp = self.reviewer, self.member, self.vp
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            errors = []

            def visit(user, path):
                page = browser.new_page(viewport={"width": 1366, "height": 900})
                page.set_default_timeout(5000)
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.context.add_cookies(cookies[user])
                page.goto(self.live_server_url + path)
                return page

            page = visit(reviewer, "/finance/")
            page.get_by_text("To verify", exact=False).first.click()
            inspect_layout(self, page, "b-queue")
            page.get_by_text("Welcome posters", exact=False).click()
            page.get_by_role("button", name="View image 1").press("Enter")
            page.locator("[data-inspect] img").wait_for()
            self.assertTrue(page.locator("[data-inspect] button:focus").count())
            page.get_by_role("button", name="Hide image 1").click()
            page.route("**/receipts/images/**", lambda route: route.abort())
            page.locator("[data-inspect] button").press("Enter")
            page.get_by_text("Can’t open this receipt", exact=False).wait_for()
            self.assertTrue(page.locator("[data-inspect] button:focus").count())
            page.unroute("**/receipts/images/**")
            page.locator("[data-inspect] button").press("Enter")
            page.locator("[data-inspect] img").wait_for()
            page.locator("[data-inspect] button").click()
            page.emulate_media(reduced_motion="reduce")
            page.locator("#id_merchant").fill("North Print")
            page.locator("#id_checked").check()
            with patch(SIMULATED, side_effect=TimeoutError):
                page.locator("#analyze").press("Enter")
                page.get_by_text("AI timed out", exact=False).wait_for()
            self.assertEqual(page.locator("#id_merchant").input_value(), "North Print")
            with patch(
                SIMULATED,
                return_value=dict(
                    merchant="North Pr1nt",
                    date="2026-11-12",
                    subtotal="40.00",
                    total="47.60",
                    category=str(category.pk),
                ),
            ):
                page.locator("#analyze").press("Enter")
                page.get_by_text("Receipt total differs", exact=False).wait_for()
            page.locator("[data-inspect] img").wait_for()
            page.locator("#apply-draft").press("Enter")
            self.assertFalse(page.locator("#id_checked").is_checked())
            self.assertEqual(page.locator("#id_merchant").input_value(), "North Print")
            self.assertEqual(page.locator("#id_total").input_value(), "47.60")
            self.assertEqual(page.locator("#id_tax").input_value(), "")
            inspect_layout(self, page, "ai-review")
            # A fresh page discards the AI draft. Check the original manual path too.
            manual = visit(reviewer, f"/finance/requests/{pk}/")
            self.assertEqual(manual.locator("#id_total").input_value(), "")
            for name, value in dict(
                merchant="North Print",
                date="2026-11-12",
                subtotal="40.00",
                tax="1.60",
                total="41.60",
            ).items():
                manual.locator("#id_" + name).fill(value)
            manual.locator("#id_category").select_option(str(category.pk))
            manual.locator("#id_checked").check()
            inspect_layout(self, manual, "b-verify")
            manual.close()
            page.locator("#id_tax").fill("1.60")
            page.locator("#id_total").fill("41.60")
            page.locator("#id_checked").check()
            page.locator("[value=forward]").click()
            page.wait_for_url("**/finance/")
            page = visit(vp, "/finance/?stage=vp")
            page.get_by_text("Welcome posters", exact=False).click()
            page.locator("#id_amount").fill("38.00")
            page.locator("#id_reason").fill("Excluded a personal print.")
            page.locator("#id_checked").check()
            page.locator("[value=approve]").click()
            page.get_by_text("This exceeds", exact=False).wait_for()
            page.locator("#id_overrun").fill("Covered by the club’s printing reserve.")
            self.assertFalse(page.locator("#id_checked").is_checked())
            self.assertIn("-$3.00", page.locator("#after-approval").inner_text())
            page.locator("#id_checked").check()
            inspect_layout(self, page, "b-decision")
            page.set_viewport_size({"width": 390, "height": 844})
            page.locator("[value=approve]").click()
            page.wait_for_url("**/finance/log/")
            inspect_layout(self, page, "b-log")
            page.get_by_text("Check balances", exact=False).click()
            inspect_layout(self, page, "b-budgets")
            page.get_by_text("Winter workshop", exact=False).first.click()
            inspect_layout(self, page, "b-edit")
            page = visit(member, f"/purchases/{pk}/")
            self.assertIn("$38.00", page.inner_text("main"))
            self.assertNotIn("reserve", page.inner_text("main"))
            inspect_layout(self, page, "b-tracking")
            self.assertEqual(errors, [])
            browser.close()
