from django.test import LiveServerTestCase
from playwright.sync_api import sync_playwright

from . import test_payments
from .browser_checks import inspect_layout


class PaymentJourney(LiveServerTestCase):
    def test_cheque_handoff(self):
        case = test_payments.Payments()
        case.setUp()
        self.client.force_login(case.other)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            page.set_default_timeout(6000)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.context.add_cookies(
                [
                    dict(name=c.key, value=c.value, url=self.live_server_url)
                    for c in self.client.cookies.values()
                ]
            )
            page.goto(self.live_server_url + "/finance/payments/")
            for box in page.locator("[name=expense]").all():
                box.check()
            inspect_layout(self, page, "c-payments")

            def click(label):
                page.get_by_role("button", name=label, exact=True).click()

            def fill(name, value):
                page.locator(f'[name="{name}"]').fill(value)

            click("Create draft")
            fill("submit-reference", "CR-2627-007")
            fill("submit-evidence", "Workshop filing 07")
            inspect_layout(self, page, "c-draft")
            click("Record submission")
            page.locator("summary", has_text="Place on hold").click()
            fill("hold-reported", "125.00")
            fill("hold-reason", "Waiting for the item breakdown")
            click("Place on hold")
            inspect_layout(self, page, "c-hold")
            page.locator("summary", has_text="Record cheque receipt").click()
            fill("receive-evidence", "Cheque register 07")
            click("Record cheque receipt")
            fill("close-total", "124.00")
            fill(f"close-paid{case.a.pk}", "85.00")
            fill(f"close-why{case.a.pk}", "Delivery excluded by the issuer")
            fill(f"close-paid{case.b.pk}", "40.00")
            fill("close-evidence", "Signed pickup 07")
            page.locator("[name=close-confirmed]").check()
            click("Confirm cheque handoff")
            page.locator('[role="alert"]:focus').wait_for()
            self.assertFalse(page.locator("[name=close-confirmed]").is_checked())
            self.assertEqual(
                page.locator(f"[name=close-paid{case.a.pk}]").input_value(), "85.00"
            )
            fill("close-total", "125.00")
            page.locator("[name=close-confirmed]").check()
            self.assertIn("match", page.locator("[data-split]").inner_text())
            inspect_layout(self, page, "c-split")
            page.set_viewport_size({"width": 390, "height": 850})
            click("Confirm cheque handoff")
            page.get_by_text("Reconciled", exact=True).first.wait_for()
            self.assertEqual(
                page.locator("tfoot td").all_text_contents(), ["$140.00", "$130.00", "$125.00"]
            )
            inspect_layout(self, page, "c-closed")
            page.goto(self.live_server_url + "/finance/log/")
            inspect_layout(self, page, "c-log")
            self.assertEqual(errors, [])
            browser.close()
