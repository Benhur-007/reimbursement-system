import os
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.db import DatabaseError
from django.test import LiveServerTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import sync_playwright

from ledger.browser_checks import inspect_layout
from ledger.models import AuditEvent, ReceiptFile, Request, Role
from ledger.previews import SCREENS
from ledger.test_evidence import picture

from .access import change_role
from .test_access import members
from .throttle import LoginThrottle


class PortalTests(TestCase):
    def setUp(self):
        self.admin, self.reviewer, self.member = members()
        change_role(self.admin, account=self.reviewer, role=Role.FINANCE, reason="Rotation")

    def test_navigation_follows_current_grants(self):
        self.client.force_login(self.reviewer)
        page = self.client.get("/account/")
        self.assertContains(page, "Review queue")
        self.assertNotContains(page, "Manage roles")
        self.assertNotContains(page, "VP decision")
        self.assertEqual(self.client.get(reverse("catalog", args=["fund"])).status_code, 403)
        change_role(self.admin, revoke_id=self.reviewer.grants.get().pk, reason="Complete")
        self.assertContains(self.client.get(reverse("queue")), "Access denied", status_code=403)
        self.assertNotContains(self.client.get("/receipts/"), "Review queue")

    def test_all_previews_require_login_and_deny_writes(self):
        for screen in SCREENS:
            self.assertEqual(self.client.get(reverse(screen)).status_code, 302)
        change_role(self.admin, account=self.member, role=Role.VP, reason="Term")
        self.client.force_login(self.member)
        for screen in SCREENS:
            with self.subTest(screen=screen):
                url = reverse(screen)
                page = self.client.get(url)
                self.assertContains(page, "Design preview")
                self.assertIn("no-store", page["Cache-Control"])
                self.assertEqual(self.client.post(url, {"amount": "800"}).status_code, 405)
        self.assertFalse(Request.objects.exists())
        self.assertFalse(ReceiptFile.objects.exists())

    def test_admin_and_staff_are_not_finance(self):
        self.member.is_staff = self.member.is_superuser = True
        self.member.save()
        for user in (self.admin, self.member):
            self.client.force_login(user)
            self.assertNotContains(self.client.get("/account/"), "Review queue")
            for screen in ("queue", "log", "payments", "budgets"):
                self.assertEqual(self.client.get(reverse(screen)).status_code, 403)
            self.assertEqual(
                self.client.get(reverse("verification", args=[1])).status_code, 403
            )
            self.assertEqual(self.client.get(reverse("purchase")).status_code, 200)
            for name in ("purchase", "tracking", "correction"):
                self.assertEqual(self.client.get(f"/preview/{name}/").status_code, 404)

    def test_expired_vp_is_denied(self):
        future = timezone.now() + timedelta(hours=1)
        change_role(
            self.admin, account=self.member, role="vp", expires_at=future, reason="Term"
        )
        self.client.force_login(self.member)
        with patch("accounts.access.timezone.now", return_value=future):
            self.assertEqual(
                self.client.get(reverse("catalog", args=["fund"])).status_code, 403
            )
            self.assertNotContains(self.client.get("/account/"), "Review queue")

    def test_denied_and_invalid_grants_have_feedback_and_no_success(self):
        self.client.force_login(self.admin)
        data = dict(account=self.member.pk, role="vp", reason="Event")
        page = self.client.post("/roles/", dict(data, expires_at="2001-01-01T09:00"))
        self.assertContains(page, "Choose a future", status_code=400)
        self.assertContains(page, 'value="Event"', status_code=400)
        self.assertEqual(
            self.client.post("/roles/", dict(data, account=self.admin.pk)).status_code, 400
        )
        denial = self.client.post(
            "/roles/", dict(revoke_id=self.admin.grants.get().pk, reason="Test")
        )
        self.assertContains(denial, "Access unchanged", status_code=403)
        self.assertFalse(self.member.grants.exists())
        self.assertEqual(AuditEvent.objects.count(), 1)

    def test_unconfirmed_role_change_is_never_reported_as_success(self):
        self.client.force_login(self.admin)
        with patch("accounts.views.change_role", side_effect=DatabaseError("private detail")):
            page = self.client.post(
                "/roles/", dict(account=self.member.pk, role="vp", reason="Term")
            )
        self.assertContains(page, "Check active grants", status_code=503)
        self.assertNotContains(page, "private detail", status_code=503)
        self.assertNotContains(self.client.get("/account/"), "Role granted.")

    def test_fixed_assets_and_upload_limit(self):
        for ext in ("css", "js"):
            self.assertEqual(self.client.get(f"/assets/portal.{ext}").status_code, 200)
        self.assertEqual(self.client.get("/assets/receipts/1").status_code, 404)
        self.assertEqual(self.client.get("/assets/config/settings.py").status_code, 404)
        page = self.client.post("/receipts/", {}, CONTENT_LENGTH="16000001")
        self.assertContains(page, "Request too large", status_code=413)


class PortalBrowserTests(LiveServerTestCase):
    def test_responsive_portal(self):
        self.enterContext(patch("accounts.views.login_throttle", LoginThrottle()))
        admin, vp, member = members()
        for user in (admin, vp, member):
            user.set_password("fictional-browser-portal")
            user.save()
        change_role(admin, account=vp, role="vp", reason="Fictional term")
        root = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(PRIVATE_RECEIPTS=Path(root)))
        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch(channel="chrome")
        self.addCleanup(browser.close)
        errors = []

        def visit(page, name):
            response = page.goto(self.live_server_url + reverse(name))
            self.assertTrue(response.ok, name)
            self.assertEqual(page.locator("h1").count(), 1)
            self.assertTrue(
                page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
            )
            self.assertTrue(page.evaluate("document.styleSheets.length > 0"))
            if name in SCREENS:
                self.assertEqual(
                    page.locator("main form, main button, main :enabled").count(), 0
                )

        def capture(page, name):
            inspect_layout(self, page, name)
            if os.environ.get("PORTAL_SCREENSHOTS") == "1":
                page.screenshot(path=f".local/03/{name}.png", full_page=True)

        def signin(user):
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            page.set_default_timeout(6000)
            page.on("pageerror", lambda error: errors.append(str(error)))
            if user == member:
                visit(page, "home")
                capture(page, "status")
            visit(page, "login")
            if user == member:
                capture(page, "login")
                page.emulate_media(color_scheme="light")
                theme = page.get_by_label("Colour theme")
                theme.select_option("dark")
                dark = page.evaluate(
                    "getComputedStyle(document.documentElement).backgroundColor"
                )
                page.reload()
                self.assertEqual(theme.input_value(), "dark")
                self.assertEqual(
                    page.evaluate("getComputedStyle(document.documentElement).backgroundColor"),
                    dark,
                )
                theme.select_option("light")
                self.assertNotEqual(
                    page.evaluate("getComputedStyle(document.documentElement).backgroundColor"),
                    dark,
                )
                page.emulate_media(color_scheme="dark")
                theme.select_option("auto")
                self.assertEqual(
                    page.evaluate("getComputedStyle(document.documentElement).backgroundColor"),
                    dark,
                )
                page.emulate_media(color_scheme="light")
                page.set_viewport_size({"width": 375, "height": 812})

                page.get_by_label("Username").fill(user.username)
                page.get_by_label("Password").fill("incorrect")
                page.get_by_role("button", name="Sign in").click()
                page.get_by_role("alert").wait_for()
                capture(page, "login-error")
                self.assertEqual(page.get_by_label("Password").input_value(), "")
                page.set_viewport_size({"width": 1366, "height": 900})
            page.get_by_label("Username").fill(user.username)
            page.get_by_label("Password").fill("fictional-browser-portal")
            page.get_by_role("button", name="Sign in").click()
            page.wait_for_url("**/account/")
            return page

        plain = browser.new_page(
            java_script_enabled=False, viewport={"width": 375, "height": 812}
        )
        visit(plain, "login")
        plain.get_by_label("Username").fill(member.username)
        plain.get_by_label("Password").fill("fictional-browser-portal")
        plain.get_by_role("button", name="Sign in").click()
        plain.get_by_role("link", name="Private receipts").click()
        plain.wait_for_url("**/receipts/")
        plain.locator("#images").set_input_files(
            [{"name": "mock.png", "mimeType": "image/png", "buffer": picture().read()}] * 6
        )
        plain.get_by_role("button", name="Store privately").click()
        plain.get_by_text("Check your entry").wait_for(timeout=6000)
        plain.close()

        page = signin(member)
        capture(page, "empty")
        settings = page.locator(".preferences summary")
        settings.press("Enter")
        page.keyboard.press("Tab")
        self.assertTrue(page.locator("#theme:focus").count())
        page.locator("#theme").select_option("dark")
        page.keyboard.press("Escape")
        self.assertTrue(page.locator(".preferences summary:focus").count())
        settings.click()
        page.locator("#theme").select_option("auto")
        page.locator("h1").click()
        self.assertFalse(page.locator(".preferences[open]").count())
        for url, status, name in (
            (reverse("queue"), 403, "denied"),
            ("/not-here/", 404, "missing"),
        ):
            self.assertEqual(page.goto(self.live_server_url + url).status, status)
            capture(page, name)
        visit(page, "account")
        self.assertFalse(page.get_by_text("Review queue").count())
        page.set_viewport_size({"width": 375, "height": 812})
        menu = page.get_by_role("button", name="Menu")
        menu.wait_for(state="visible")
        self.assertFalse(page.locator("#navigation").is_visible())
        menu.press("Enter")
        settings.press("Enter")
        self.assertTrue(page.get_by_role("button", name="Sign out").is_visible())
        page.keyboard.press("Escape")
        self.assertTrue(page.locator(".preferences summary:focus").count())
        self.assertTrue(page.locator("#navigation").is_visible())
        page.keyboard.press("Escape")
        self.assertTrue(menu.evaluate("el => el === document.activeElement"))
        menu.press("Enter")
        menu.press("Escape")
        self.assertFalse(page.locator("#navigation").is_visible())
        menu.press("Enter")
        link = page.get_by_role("link", name="Private receipts")
        link.press("Escape")
        self.assertTrue(menu.evaluate("el => el === document.activeElement"))
        self.assertFalse(link.is_visible())
        menu.click()
        link.click()
        files = page.locator("#images")
        upload = {"name": "mock.png", "mimeType": "image/png", "buffer": b"invalid"}
        files.set_input_files(upload)
        page.get_by_role("button", name="Store privately").click()
        page.get_by_role("alert").wait_for()
        self.assertEqual(page.locator("input[aria-invalid=true]").count(), 1)
        capture(page, "upload-error")
        upload["buffer"] = picture().read()
        files.set_input_files([upload] * 6)
        self.assertFalse(page.locator("#upload-error, #images[aria-invalid]").count())
        self.assertEqual(files.get_attribute("aria-describedby"), "limits")
        self.assertFalse(files.evaluate("el => el.validity.valid"))
        files.set_input_files(upload)
        page.get_by_role("button", name="Store privately").click()
        page.get_by_text("Images stored privately", exact=False).wait_for()
        capture(page, "stored")
        visit(page, "purchase")
        capture(page, "no-events")

        page = signin(admin)
        visit(page, "roles")
        capture(page, "roles")
        page.set_viewport_size({"width": 320, "height": 700})
        visit(page, "roles")
        page.get_by_text("Revoke Finance VP", exact=False).click()
        page.get_by_label("Reason for revocation").last.fill("End of term")
        page.get_by_role("button", name="Confirm revocation").click()
        page.get_by_text("Role revoked.").wait_for()
        visit(page, "roles")
        page.locator("#id_account").select_option(label=vp.username)
        page.locator("#id_role").select_option("vp")
        page.locator("#id_expires_at").fill("2099-04-12T12:00")
        page.locator("#id_reason").fill("New rotation")
        page.get_by_role("button", name="Grant role").click()
        page.get_by_text("Role granted.").wait_for()
        page = signin(vp)
        page.emulate_media(reduced_motion="reduce")
        for width in (1366, 1024, 768, 390, 320):
            page.set_viewport_size({"width": width, "height": 900})
            for name in (
                "account",
                "receipts",
                "purchase",
                "queue",
                "log",
                "budgets",
                *SCREENS,
            ):
                visit(page, name)
                if width == 1366 and name in SCREENS:
                    capture(page, name)
                if name == "queue" and width == 1366:
                    inspect_layout(self, page, "navigation", open_menu=True)
        visit(page, "payments")
        self.assertEqual(
            page.locator("tfoot td").all_text_contents(), ["$140.00", "$130.00", "$125.00"]
        )
        self.assertEqual(errors, [])
