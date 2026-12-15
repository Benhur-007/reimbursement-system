import os
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import LiveServerTestCase
from playwright.sync_api import sync_playwright

from accounts.models import User
from accounts.throttle import LoginThrottle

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
        returned(original, reviewer)
        stage(owner, [picture()])
        image = {"name": "workshop.png", "mimeType": "image/png", "buffer": picture().read()}
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            page.set_default_timeout(6000)

            def inspect(name):
                for width in (1366, 390, 320, 900):
                    page.set_viewport_size({"width": width, "height": 850})
                    for scale in (100, 125, 150, 200):
                        page.evaluate(
                            "n => document.documentElement.style.fontSize = n+'%'", scale
                        )
                        self.assertTrue(
                            page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
                            (name, width, scale),
                        )
                        if (
                            scale == 100
                            and width in (1366, 390)
                            and os.environ.get("MEMBER_SCREENSHOTS")
                        ):
                            suffix = "-mobile" if width == 390 else ""
                            page.locator("#menu").wait_for(
                                state="visible" if suffix else "hidden"
                            )
                            page.evaluate("window.scrollTo(0, 0)")
                            height = page.evaluate("document.documentElement.scrollHeight")
                            page.set_viewport_size({"width": width, "height": height})
                            page.screenshot(
                                path=f".local/04a/{name}{suffix}.png", animations="disabled"
                            )
                page.evaluate("document.documentElement.style.fontSize = ''")
                page.set_viewport_size({"width": 1366, "height": 900})

            page.goto(self.live_server_url + "/login/")
            page.get_by_label("Username").fill(owner.username)
            page.get_by_label("Password").fill("fictional-browser-member")
            page.get_by_role("button", name="Sign in").click()
            page.wait_for_url("**/account/")
            page.locator("main").get_by_text("New purchase", exact=False).click()
            page.locator("#id_event").select_option(str(event.pk))
            page.get_by_label("Purpose").fill("Poster printing")
            page.get_by_label("Requested amount").fill("41.60")
            page.get_by_label("Contact email").fill("team@example.test")
            page.locator("[name=evidence]").check()
            page.locator("#images").set_input_files(dict(image, buffer=b"fake"))
            page.get_by_text("Submit and add another").click()
            page.get_by_role("alert").wait_for()
            self.assertTrue(page.locator("[name=evidence]").is_checked())
            page.locator("#images").set_input_files(image)
            inspect("purchase")
            page.get_by_text("Submit and add another").click()
            page.get_by_text("submitted for review", exact=False).wait_for()
            self.assertEqual(page.locator("#id_event").input_value(), str(event.pk))
            self.assertEqual(
                page.get_by_label("Contact email").input_value(), "team@example.test"
            )
            self.assertEqual(page.get_by_label("Purpose").input_value(), "")
            self.assertEqual(page.locator("[name=evidence]").count(), 0)
            page.get_by_label("Purpose").fill("Workshop supplies")
            page.get_by_label("Requested amount").fill("212.48")
            page.locator("#images").set_input_files(image)
            page.get_by_text("Submit purchase", exact=False).click()
            page.get_by_text("All reimbursements", exact=False).click()
            page.get_by_text("$286.08").wait_for()
            inspect("overview")
            page.set_viewport_size({"width": 390, "height": 844})
            page.get_by_text("Correct R-", exact=False).click()
            page.locator("[name=evidence]").last.uncheck()
            page.locator("#images").set_input_files(image)
            page.get_by_label("Requested amount").fill("30.00")
            inspect("correction")
            page.set_viewport_size({"width": 390, "height": 844})
            page.get_by_text("Resubmit for review", exact=False).click()
            page.get_by_text("Resubmitted", exact=True).wait_for()
            inspect("history")
            with page.expect_download():
                page.get_by_role("link", name="Revision 1, download image 2").click()
            browser.close()
        self.assertEqual(original.request.revisions.count(), 2)
        self.assertEqual(Revision.objects.count(), 4)
