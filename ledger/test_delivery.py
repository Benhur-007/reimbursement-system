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
