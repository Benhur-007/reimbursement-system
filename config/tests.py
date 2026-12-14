from unittest.mock import patch

from django.db import DatabaseError
from django.test import LiveServerTestCase, SimpleTestCase, TestCase
from playwright.sync_api import sync_playwright


class PageTests(TestCase):
    def test_home(self):
        response = self.client.get("/")
        self.assertContains(response, "Connected")
        self.assertTemplateUsed(response, "home.html")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")


class BoundaryTests(SimpleTestCase):
    def test_unavailable_database_returns_generic_error(self):
        with patch("config.views.connection") as unavailable:
            unavailable.cursor.side_effect = DatabaseError("private detail")
            response = self.client.get("/")
        self.assertContains(response, "Unavailable", status_code=503)
        self.assertNotContains(response, "private detail", status_code=503)

    def test_unknown_host_denied(self):
        self.assertEqual(self.client.get("/", HTTP_HOST="outside.invalid").status_code, 400)

    def test_page_is_read_only(self):
        self.assertEqual(self.client.post("/").status_code, 405)


class BrowserTests(LiveServerTestCase):
    def test_desktop_and_phone(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome")
            try:
                page = browser.new_page()
                for width in (1280, 375):
                    page.set_viewport_size({"width": width, "height": 800})
                    self.assertTrue(page.goto(self.live_server_url).ok)
                    page.get_by_role("link", name="Check again").click()
                    page.get_by_text("Connected", exact=True).wait_for(timeout=5000)
                    self.assertTrue(page.evaluate("document.body.scrollWidth <= innerWidth"))
            finally:
                browser.close()
