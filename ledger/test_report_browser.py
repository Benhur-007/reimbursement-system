from django.test import LiveServerTestCase
from playwright.sync_api import sync_playwright

from . import test_payments
from .browser_checks import inspect_layout


class ReportJourney(LiveServerTestCase):
    def test_reports(self):
        case = test_payments.Payments()
        case.setUp()
        case.draft("e_transfer")
        case.submit()
        case.step("close", total=12500, confirmed=True, items=case.items, evidence="Transfer")
        case.expense(4160, 4160)
        self.client.force_login(case.other)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            page = browser.new_page(reduced_motion="reduce")
            page.set_default_timeout(5000)
            page.context.add_cookies(
                [
                    dict(name=c.key, value=c.value, url=self.live_server_url)
                    for c in self.client.cookies.values()
                ]
            )
            page.goto(self.live_server_url + "/finance/reports/")
            inspect_layout(self, page, "reports")
            page.set_viewport_size({"width": 390, "height": 850})
            page.reload()
            self.assertFalse(page.locator("#id_state").is_visible())
            inspect_layout(self, page, "reports-compact")
            page.locator("[data-default-filters] summary").press("Enter")
            page.locator("summary", has_text="By category").press("Enter")
            page.locator("details tbody th", has_text="Materials").first.wait_for()
            page.locator("#id_state").select_option("reduced")
            page.get_by_role("button", name="Apply filters").press("Enter")
            self.assertEqual(
                page.locator(".totals dd").all_text_contents(),
                ["$100.00", "$90.00", "$85.00", "$0.00", "$10.00", "$5.00"],
            )
            with page.expect_download() as download:
                page.get_by_text("Download CSV").click()
            self.assertEqual(len(download.value.path().read_text().splitlines()), 2)
            page.get_by_text("Payment P-").click()
            page.get_by_text("Reconciled", exact=True).first.wait_for()
            browser.close()
