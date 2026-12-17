from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from time import monotonic, sleep
from unittest.mock import patch

from django.test import Client
from django.utils import timezone

from accounts import delivery
from accounts.access import change_role
from accounts.models import User
from accounts.test_rehash import web_connection

from .models import Review, Revision, RoleGrant
from .storage import read_verified
from .test_evidence import picture
from .test_member import MemberCase
from .test_permissions import connect_as


class PendingRequest(MemberCase):
    def setUp(self):
        super().setUp()
        self.send(uploads=[picture()])
        self.row = Revision.objects.get()
        self.admin = User.objects.create_user("birch")
        RoleGrant.objects.create(account=self.admin, role="admin", granted_by=self.owner)
        self.grant = RoleGrant.objects.create(
            account=self.other, role="finance", granted_by=self.admin
        )
        self.client.force_login(self.other)

    def replace(self):
        change_role(self.admin, revoke_id=self.grant.pk, reason="Term ended")
        change_role(self.admin, account=self.other, role="finance", reason="New term")

    def test_expiry_during_final_grant_read(self):
        expires = timezone.now() + timedelta(minutes=5)
        self.grant.expires_at = expires
        self.grant.save()
        original = delivery.grants
        with patch.object(
            timezone, "now", return_value=expires - timedelta(minutes=1)
        ) as clock:

            def delayed(*args):
                result = original(*args)
                if read.call_count == 2:
                    clock.return_value = expires
                return result

            with patch.object(delivery, "grants", side_effect=delayed) as read:
                response = self.client.get("/finance/")
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(b"Art supplies", response.content)

    def test_download_during_replacement(self):
        path = f"/receipts/images/{self.row.images.get().pk}/"

        def interrupt(file):
            data = read_verified(file)
            self.replace()
            return data

        with web_connection(), patch("ledger.views.read_verified", interrupt):
            denied = self.client.get(path)
        self.assertEqual(denied.status_code, 403)
        self.assertNotIn("Content-Disposition", denied)
        self.assertNotIn(b"PNG", denied.content)
        self.assertEqual(self.client.get(path).status_code, 200)

    def blocked_return(self, interrupt):
        url = f"/finance/requests/{self.row.request_id}/"
        ticket = self.client.get(url).context["ticket"]

        def post():
            with web_connection():
                return self.client.post(
                    url, {"ticket": ticket, "op": "return", "message-reason": "Replace image"}
                )

        with ThreadPoolExecutor(max_workers=1) as worker:
            with connect_as("tester") as lock, lock.transaction(), lock.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM ledger_request WHERE id=%s FOR NO KEY UPDATE",
                    [self.row.request_id],
                )
                future = worker.submit(post)
                deadline = monotonic() + 5
                while True:
                    cursor.execute("SELECT pg_stat_clear_snapshot()")
                    cursor.execute(
                        "SELECT EXISTS(SELECT FROM pg_stat_activity WHERE pg_backend_pid()=ANY(pg_blocking_pids(pid)))"
                    )
                    if cursor.fetchone()[0]:
                        break
                    self.assertLess(monotonic(), deadline)
                    sleep(0.02)
                interrupt()
            self.assertEqual(future.result().status_code, 403)
        self.assertFalse(Review.objects.exists())
        self.assertEqual(self.row.request.status, "submitted")

    def test_logout_during_lock_wait(self):
        tab = Client()
        tab.cookies.update(self.client.cookies)
        self.blocked_return(lambda: self.assertEqual(tab.post("/logout/").status_code, 302))

    def test_replacement_during_lock_wait(self):
        self.blocked_return(self.replace)


class TemporaryGrant(MemberCase):
    def setUp(self):
        super().setUp()
        self.send(uploads=[picture()])
        self.image = Revision.objects.get().images.get()
        self.paths = [f"/receipts/images/{self.image.pk}/", f"/receipts/{self.image.file_id}/"]
        self.admin = User.objects.create_user("private-directory-entry")
        RoleGrant.objects.create(account=self.admin, role="admin", granted_by=self.owner)
        self.client.force_login(self.other)

    def during_grant(self, path, role, ending):
        # Leave real view queries, storage and authorization intact. Insert the
        # grant immediately after capture, and end it before the final read.
        capture = delivery.grants
        now = timezone.now
        expires = now() + timedelta(minutes=5)
        grant = None
        ended = False

        def snapshot(actor, roles):
            nonlocal grant, ended
            if grant is None:
                initial = capture(actor, roles)
                change_role(
                    self.admin,
                    account=self.other,
                    role=role,
                    expires_at=expires,
                    reason="Brief coverage",
                )
                grant = self.other.grants.get(role=role, revoked_at=None)
                return initial
            if ending == "revoke":
                change_role(self.admin, revoke_id=grant.pk, reason="Coverage ended")
            ended = True
            return capture(actor, roles)

        def clock():
            return expires if ended and ending == "expire" else now()

        with web_connection():
            try:
                with (
                    patch.object(delivery, "grants", snapshot),
                    patch.object(timezone, "now", clock),
                ):
                    response = self.client.get(path)
                self.assertIsNotNone(grant)
                return response
            finally:
                # A denied view can stop before the final read. Also clean up
                # simulated expiries while PostgreSQL still sees the grant.
                if grant and (not ended or ending == "expire"):
                    change_role(self.admin, revoke_id=grant.pk, reason="End scenario")

    def test_temporary_access(self):
        cases = [
            (self.paths[0], "finance", 404),
            (self.paths[1], "finance", 404),
            ("/receipts/", "finance", 200),
            ("/roles/", "admin", 403),
            ("/account/", "vp", 200),
            ("/account/", "admin", 200),
        ]
        for path, role, status in cases:
            for ending in ("revoke", "expire"):
                with self.subTest(path=path, role=role, ending=ending):
                    with patch("ledger.views.read_verified", wraps=read_verified) as read:
                        response = self.during_grant(path, role, ending)
                    read.assert_not_called()
                    self.assertEqual(response.status_code, status)
                    self.assertNotIn("Content-Disposition", response)
                    self.assertNotIn(read_verified(self.image.file), response.content)
                    for private in [
                        *self.paths,
                        "private-directory-entry",
                        "Grant role",
                        'href="/roles/',
                        'href="/finance/',
                        "Art supplies",
                        f"Request R-{self.image.revision.request_id}",
                    ]:
                        self.assertNotIn(private.encode(), response.content)

    def test_report_navigation_cannot_gain_admin(self):
        change_role(self.admin, account=self.other, role="finance", reason="Reviewer")
        for ending in ("revoke", "expire"):
            with self.subTest(ending=ending):
                page = self.during_grant("/finance/reports/", "admin", ending)
                self.assertContains(page, "Download CSV")
                self.assertNotContains(page, 'href="/roles/')

    def test_authorized_access_and_owner_logout(self):
        change_role(self.admin, account=self.other, role="finance", reason="Reviewer")
        original = read_verified(self.image.file)
        with web_connection():
            self.client.force_login(self.admin)
            self.assertContains(self.client.get("/roles/"), "Grant role")
            for actor in (self.other, self.owner):
                self.client.force_login(actor)
                self.assertContains(self.client.get("/receipts/"), self.paths[0])
                for path in self.paths:
                    self.assertEqual(self.client.get(path).content, original)
            tab = Client()
            tab.cookies.update(self.client.cookies)

            def sign_out(file):
                data = read_verified(file)
                self.assertEqual(tab.post("/logout/").status_code, 302)
                return data

            with patch("ledger.views.read_verified", sign_out):
                denied = self.client.get(self.paths[1])
            self.assertEqual(denied.status_code, 403)
            self.assertNotIn("Content-Disposition", denied)
            self.assertNotIn(original, denied.content)
