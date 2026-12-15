from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import LiveServerTestCase
from playwright.sync_api import sync_playwright

from ledger.models import Role, RoleGrant
from ledger.test_evidence import picture

from .models import User
from .throttle import LoginThrottle


class AccessBrowserTests(LiveServerTestCase):
    def test_member_privacy_and_admin_grant(self):
        self.enterContext(patch("accounts.views.login_throttle", LoginThrottle()))
        member = User.objects.create_user("maple", password="fictional-browser-member")
        admin = User.objects.create_user("juniper", password="fictional-browser-admin")
        RoleGrant.objects.create(account=admin, role=Role.ADMIN, granted_by=member)
        with (
            TemporaryDirectory() as folder,
            self.settings(PRIVATE_RECEIPTS=Path(folder)),
            sync_playwright() as pw,
        ):
            browser = pw.chromium.launch(channel="chrome")
            try:
                page = browser.new_page()
                page.set_default_timeout(6000)

                def sign_in(user, password):
                    page.goto(self.live_server_url + "/login/")
                    page.get_by_label("Username").fill(user.username)
                    page.get_by_label("Password").fill(password)
                    page.get_by_role("button", name="Sign in").click()
                    page.wait_for_url("**/account/")

                sign_in(member, "fictional-browser-member")
                page.get_by_role("link", name="Private receipts").click()
                page.locator("input[type=file]").set_input_files(
                    {
                        "name": "fictional.png",
                        "mimeType": "image/png",
                        "buffer": picture().read(),
                    }
                )
                page.get_by_role("button", name="Store privately").click()
                link = page.get_by_role("link", name="Download image")
                path = link.get_attribute("href")
                with page.expect_download() as result:
                    link.click()
                self.assertEqual(result.value.suggested_filename, "receipt.png")
                page.locator(".preferences summary").click()
                page.get_by_role("button", name="Sign out").click()
                page.wait_for_url("**/login/")
                sign_in(admin, "fictional-browser-admin")
                self.assertEqual(page.request.get(self.live_server_url + path).status, 404)
                page.get_by_role("link", name="Manage roles").click()
                page.get_by_label("Account").select_option(label=member.username)
                page.get_by_label("Role", exact=False).first.select_option("finance")
                page.locator("#id_reason").fill("Workshop coverage")
                page.get_by_role("button", name="Grant role").click()
                page.wait_for_url("**/account/")
                self.assertEqual(page.request.get(self.live_server_url + path).status, 404)
            finally:
                browser.close()
        self.assertEqual(member.grants.get().role, Role.FINANCE)
