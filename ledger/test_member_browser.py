import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import LiveServerTestCase
from playwright.sync_api import sync_playwright

from accounts.models import User
from accounts.throttle import LoginThrottle

from .browser_checks import inspect_layout
from .models import EventBudget, FundingSource, Revision
from .storage import stage
from .submission import submit
from .test_evidence import picture
from .test_member import returned


class MemberJourney(LiveServerTestCase):
    def test_submit_track_and_replace(self):
        self.enterContext(patch("accounts.views.login_throttle", LoginThrottle()))
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(PRIVATE_RECEIPTS=Path(folder)))
        owner = User.objects.create_user(
            "fern",
            first_name="Fern",
            email="fern@example.test",
            password="fictional-browser-member",
        )
        reviewer = User.objects.create_user("sage")
        fund = FundingSource.objects.create(
            name="Club operations", term="Fall 2026", opening_cents=50000
        )
        event = EventBudget.objects.create(
            name="Winter workshop", term=fund.term, default_fund=fund, limit_cents=40000
        )
        submit(
            owner,
            None,
            uuid.uuid4(),
            dict(
                event=event,
                amount=3200,
                purpose="Name tags for volunteers",
                contact=owner.email,
            ),
            [],
            [picture(), picture("JPEG")],
        )
        original = Revision.objects.get()
        returned(original, reviewer, "Replace image 2. Show the full total.")
        stage(owner, [picture()])
        image = {"name": "workshop.png", "mimeType": "image/png", "buffer": picture().read()}
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            page.set_default_timeout(6000)

            page.goto(self.live_server_url + "/login/")
            page.get_by_label("Username").fill(owner.username)
            page.get_by_label("Password").fill("fictional-browser-member")
            page.get_by_role("button", name="Sign in").click()
            page.wait_for_url("**/account/")
            page.get_by_role("link", name="Private receipts").click()
            inspect_layout(self, page, "library")
            page.get_by_role("link", name="Overview").click()
            page.locator("main").get_by_text("New purchase", exact=False).click()
            page.locator("#id_event").select_option(str(event.pk))
            page.get_by_label("Purpose").fill("Poster\n printing")
            page.get_by_label("Requested amount").fill("41.60")
            page.get_by_label("Contact email").fill("team@example.test")
            page.locator("[name=evidence]").check()
            page.get_by_label("Requested amount").fill("41.607")
            page.get_by_text("Submit and add another").click()
            page.get_by_role("alert").wait_for()
            self.assertTrue(
                page.get_by_role("alert").evaluate("el => document.activeElement === el")
            )
            inspect_layout(self, page, "validation")
            page.get_by_label("Requested amount").fill("41.60")
            page.locator("#images").set_input_files(dict(image, buffer=b"fake"))
            page.get_by_text("Submit and add another").click()
            page.get_by_role("alert").wait_for()
            self.assertTrue(page.locator("[name=evidence]").is_checked())
            page.locator("#images").set_input_files(image)
            self.assertEqual(page.inner_text("#review-amount"), "$41.60")
            self.assertEqual(page.inner_text("#review-count"), "2 images selected")
            self.assertEqual(page.locator(".image-meter .filled").count(), 2)
            inspect_layout(self, page, "purchase")
            page.get_by_text("Submit and add another").click()
            page.get_by_text("submitted for review", exact=False).wait_for()
            self.assertEqual(page.locator("#id_event").input_value(), str(event.pk))
            self.assertEqual(
                page.get_by_label("Contact email").input_value(), "team@example.test"
            )
            self.assertEqual(page.get_by_label("Purpose").input_value(), "")
            self.assertEqual(page.locator("[name=evidence]").count(), 0)
            inspect_layout(self, page, "another")
            page.get_by_label("Purpose").fill("Workshop supplies")
            page.get_by_label("Requested amount").fill("212.48")
            page.locator("#images").set_input_files(image)
            page.get_by_text("Submit purchase", exact=False).click()
            page.get_by_text("All reimbursements", exact=False).click()
            page.get_by_text("$286.08").wait_for()
            inspect_layout(self, page, "overview")
            self.assertEqual(
                page.locator(".legend button").evaluate_all(
                    "els => els.map(el => getComputedStyle(el, '::before').backgroundColor)"
                ),
                page.locator(".segment").evaluate_all(
                    "els => els.map(el => getComputedStyle(el).stroke)"
                ),
            )
            page.locator("#returned").press("Enter")
            self.assertEqual(page.locator("tbody:visible").count(), 1)
            self.assertEqual(page.inner_text("#matches"), "1 of 3 shown")
            self.assertIn("$32.00", page.locator("#returned").inner_text())
            self.assertIn("$254.08", page.locator(".legend").inner_text())
            self.assertEqual(page.locator(".ring .muted").count(), 1)
            page.locator("#all").click()
            self.assertEqual(page.locator("tbody:visible").count(), 3)
            page.locator("#returned").press("Enter")
            page.locator("#all").focus()
            page.keyboard.press("Tab")
            self.assertTrue(
                page.locator("#find").evaluate("el => el === document.activeElement")
            )
            page.keyboard.type("printing")
            page.get_by_text("Clear filters").click()
            self.assertEqual(page.locator("tbody:visible").count(), 3)
            page.locator("#find").fill(" poster    printing ")
            self.assertEqual(page.locator("tbody:visible").count(), 1)
            page.locator("#find").fill("")
            page.get_by_role("link", name="Name tags for volunteers").click()
            inspect_layout(self, page, "returned")
            page.get_by_text("All reimbursements", exact=False).click()
            page.set_viewport_size({"width": 390, "height": 844})
            page.get_by_text("Correct R-", exact=False).click()
            page.get_by_label("Keep image 2", exact=False).uncheck()
            page.locator("#images").set_input_files(image)
            page.get_by_label("Requested amount").fill("30.00")
            inspect_layout(self, page, "correction")
            page.set_viewport_size({"width": 390, "height": 844})
            page.get_by_text("Resubmit for review", exact=False).click()
            page.get_by_text("Revision 2 · Resubmitted", exact=True).wait_for()
            inspect_layout(self, page, "history")
            with page.expect_download():
                page.get_by_role("link", name="Revision 1, download image 2").click()
            page.locator("#menu").click()
            page.get_by_role("link", name="Private receipts").click()
            inspect_layout(self, page, "evidence")
            browser.close()
        self.assertEqual(original.request.revisions.count(), 2)
        self.assertEqual(Revision.objects.count(), 4)
