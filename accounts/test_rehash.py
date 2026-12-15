from contextlib import contextmanager
from secrets import token_urlsafe
from unittest.mock import patch

import psycopg
from django.contrib.auth.hashers import PBKDF2PasswordHasher, check_password
from django.db import connections
from django.test import TransactionTestCase

from config.settings import secret
from ledger.test_permissions import connect_as

from .models import User
from .throttle import LoginThrottle


@contextmanager
def web_connection():
    """Use real runtime privileges for the whole HTTP journey, including session writes."""
    db = connections["default"]
    original = db.settings_dict
    if original["NAME"] != "test_foundation":
        raise RuntimeError("This test requires disposable PostgreSQL")
    db.close()
    try:
        db.settings_dict = dict(original, USER="foundation_app", PASSWORD=secret("app"))
        with db.cursor() as cursor:
            cursor.execute("SELECT current_user, current_database()")
            if cursor.fetchone() != ("foundation_app", "test_foundation"):
                raise RuntimeError("Unexpected app connection")
        yield
    finally:
        db.close()
        db.settings_dict = original


class PasswordUpgradeTests(TransactionTestCase):
    def setUp(self):
        self.enterContext(patch("accounts.views.login_throttle", LoginThrottle()))
        self.password = token_urlsafe(30)
        self.hasher = PBKDF2PasswordHasher()
        self.old = self.hasher.encode(self.password, self.hasher.salt(), iterations=600_000)
        self.member = User.objects.create(username="linden", password=self.old)

    def test_restricted_login_refreshes_outdated_hash_and_session(self):
        with web_connection():
            self.assertEqual(
                self.client.post(
                    "/login/", dict(username="linden", password="wrong")
                ).status_code,
                200,
            )
            self.member.refresh_from_db()
            self.assertEqual(self.member.password, self.old)
            response = self.client.post(
                "/login/", dict(username="linden", password=self.password)
            )
            self.assertRedirects(response, "/account/")
            self.assertEqual(self.client.get("/account/").status_code, 200)
        self.member.refresh_from_db()
        self.assertFalse(self.hasher.must_update(self.member.password))
        self.assertTrue(check_password(self.password, self.member.password))

    def test_no_direct_password_write_or_general_account_access(self):
        for role in ("app", "reader", "rehash"):
            with self.subTest(role=role), connect_as(role) as db:
                db.execute("SET default_transaction_read_only=off")
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    db.execute("UPDATE accounts_user SET password='!' WHERE false")
                if role == "rehash":
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        db.execute("SELECT password FROM accounts_user")
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        db.execute("SELECT public.change_access(1,2,'vp',NULL,NULL,'denied')")
                else:
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        db.execute("SELECT public.upgrade_password_hash(1,'old','new')")

    def test_stale_login_cannot_undo_a_password_reset(self):
        reset = self.hasher.encode(token_urlsafe(28), self.hasher.salt())
        User.objects.filter(pk=self.member.pk).update(password=reset)
        with web_connection():
            self.assertFalse(self.member.check_password(self.password))
        self.member.refresh_from_db()
        self.assertEqual(self.member.password, reset)

    def test_upgrade_function_rejects_inactive_accounts_and_weak_hashes(self):
        with connect_as("rehash") as db:

            def allowed(replacement):
                return db.execute(
                    "SELECT public.upgrade_password_hash(%s,%s,%s)",
                    (self.member.pk, self.old, replacement),
                ).fetchone()[0]

            self.assertFalse(allowed("!"))
            self.assertFalse(
                allowed(self.hasher.encode(self.password, self.hasher.salt(), iterations=1000))
            )
            User.objects.filter(pk=self.member.pk).update(is_active=False)
            self.assertFalse(allowed(self.hasher.encode(self.password, self.hasher.salt())))
        self.member.refresh_from_db()
        self.assertEqual(self.member.password, self.old)
