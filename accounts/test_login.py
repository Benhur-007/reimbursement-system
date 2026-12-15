from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.test import TestCase, override_settings

from .models import User
from .throttle import LoginThrottle


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class LoginTests(TestCase):
    def setUp(self):
        self.enterContext(patch("accounts.views.login_throttle", LoginThrottle()))
        User.objects.create_user("fern", password="fictional-member")

    def attempt(self, username="fern", password="wrong"):
        return self.client.post(
            "/login/", dict(username=username, password=password)
        ).status_code

    def test_equivalent_names_share_limit(self):
        for name in ("fern", "ｆｅｒｎ", " fern ", "ｆern", "ferｎ"):
            self.assertEqual(self.attempt(name), 200)
        self.assertEqual(self.attempt("ｆｅｒｎ", "fictional-member"), 429)

    def test_address_limit_survives_success_and_different_names(self):
        for attempt in range(29):
            self.assertEqual(self.attempt(f"member-{attempt}"), 200)
        self.assertEqual(self.attempt("fern", "fictional-member"), 302)
        self.assertEqual(self.attempt("another"), 429)

    def test_simultaneous_attempts_at_start_and_expiry(self):
        limiter = LoginThrottle()
        for stamp in (0, 300):
            start = Barrier(8, timeout=10)

            def attempt(barrier=start):
                barrier.wait()
                return limiter.reserve("fern", "local") is not None

            with (
                patch("accounts.throttle.monotonic", return_value=stamp),
                ThreadPoolExecutor(max_workers=8) as pool,
            ):
                tasks = [pool.submit(attempt) for _ in range(8)]
                self.assertEqual(sum(t.result(timeout=15) for t in tasks), 5)

    def test_late_success_does_not_erase_newer_attempts(self):
        limiter = LoginThrottle()
        with patch("accounts.throttle.monotonic", return_value=0):
            first = limiter.reserve("fern", "local")
            for _ in range(4):
                self.assertIsNotNone(limiter.reserve("fern", "local"))
            limiter.succeeded(first)
            last = limiter.reserve("fern", "local")
            self.assertIsNotNone(last)
            self.assertIsNone(limiter.reserve("fern", "local"))
        with patch("accounts.throttle.monotonic", return_value=300):
            for _ in range(5):
                self.assertIsNotNone(limiter.reserve("fern", "local"))
            limiter.succeeded(last)
            self.assertIsNone(limiter.reserve("fern", "local"))
