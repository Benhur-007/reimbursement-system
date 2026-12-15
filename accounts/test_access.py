from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

import psycopg
from django.core.exceptions import PermissionDenied
from django.core.management import CommandError, call_command
from django.db import connections, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from ledger.models import AuditEvent, Request, Role, RoleGrant
from ledger.test_permissions import connect_as

from .access import active_grants, can_decide, can_review, change_role, roles
from .models import User
from .throttle import LoginThrottle


def members():
    admin, peer, member = [User.objects.create_user(name) for name in ("brook", "sage", "fern")]
    RoleGrant.objects.create(account=admin, role=Role.ADMIN, granted_by=peer)
    return admin, peer, member


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AccessTests(TestCase):
    def setUp(self):
        self.admin, self.peer, self.member = members()
        self.member.set_password("fictional-signin")
        self.member.save()
        self.enterContext(patch("accounts.views.login_throttle", LoginThrottle()))

    def test_local_provisioning(self):
        def provision(name, password, **options):
            with patch("accounts.management.commands.provision.getpass", return_value=password):
                call_command(
                    "provision", name, "Willow", "Fir", name + "@example.test", **options
                )

        with self.assertRaises(CommandError):
            provision("weak", "123")
        provision("willow", "Windy-coast-4085")
        member = User.objects.get(username="willow")
        self.assertTrue(member.check_password("Windy-coast-4085"))
        self.assertFalse(roles(member))
        with self.assertRaises(CommandError):
            provision("another", "Windy-coast-4085", first_admin=True)
        self.assertFalse(User.objects.filter(username="another").exists())

    def test_first_admin_bootstrap(self):
        RoleGrant.objects.all().delete()
        with patch(
            "accounts.management.commands.provision.getpass", return_value="Tall-pine-3519"
        ):
            call_command(
                "provision", "larch", "Larch", "Green", "larch@example.test", first_admin=True
            )
        grant = RoleGrant.objects.get()
        self.assertFalse(grant.granted_by.is_active)
        self.assertEqual(roles(grant.account), {Role.ADMIN})
        self.assertEqual(AuditEvent.objects.get().target_id, grant.pk)

    def test_session_rotation_logout_and_throttle(self):
        before = self.client.session.session_key
        data = dict(username="fern", password="fictional-signin")
        self.assertRedirects(self.client.post("/login/", data), "/account/")
        self.assertNotEqual(before, self.client.session.session_key)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.client.post("/logout/")
        self.assertEqual(self.client.get("/account/").status_code, 302)
        for _ in range(5):
            self.client.post("/login/", dict(username="fern", password="wrong"))
        self.assertEqual(self.client.post("/login/", data).status_code, 429)

    def test_deactivated_account_loses_session_and_cannot_sign_in(self):
        self.client.force_login(self.member)
        self.member.is_active = False
        self.member.save()
        self.assertEqual(self.client.get("/account/").status_code, 302)
        response = self.client.post(
            "/login/", dict(username="fern", password="fictional-signin")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/account/").status_code, 302)

    def test_member_and_staff_cannot_escalate(self):
        self.member.is_staff = self.member.is_superuser = True
        self.member.save()
        self.client.force_login(self.member)
        self.assertEqual(self.client.get("/roles/").status_code, 403)
        self.assertEqual(
            self.client.post(
                "/roles/", {"account": self.peer.pk, "role": "vp", "reason": "test"}
            ).status_code,
            403,
        )
        with self.assertRaises(PermissionDenied):
            change_role(self.member, account=self.peer, role="vp", reason="test")
        self.assertFalse(roles(self.peer))

    def test_grant_revocation_expiry_and_boundaries(self):
        purchase = Request(owner=self.member)
        self.assertFalse(can_review(self.admin, purchase))
        self.client.force_login(self.admin)
        for role in Role:
            with self.assertRaises(PermissionDenied):
                change_role(self.admin, account=self.admin, role=role, reason="self")
        self.assertEqual(
            self.client.post(
                "/roles/", dict(account=self.peer.pk, role="finance", reason="Coverage")
            ).status_code,
            302,
        )
        self.assertTrue(can_review(self.peer, purchase))
        self.assertFalse(can_decide(self.peer, purchase))
        grant = self.peer.grants.get()
        with self.assertRaises(PermissionDenied):
            change_role(self.admin, account=self.peer, role="finance", reason="duplicate")
        self.client.post("/roles/", dict(revoke_id=grant.pk, reason="End of shift"))
        self.assertFalse(can_review(self.peer, purchase))
        self.assertEqual(
            list(AuditEvent.objects.order_by("id").values_list("action", flat=True)),
            ["grant", "revoke"],
        )
        future = timezone.now() + timedelta(hours=1)
        change_role(
            self.admin, account=self.peer, role="vp", reason="Coverage", expires_at=future
        )
        self.assertTrue(can_decide(self.peer, purchase))
        self.assertFalse(can_review(self.peer, Request(owner=self.peer)))
        self.assertFalse(can_decide(self.peer, Request(owner=self.peer)))
        with patch("accounts.access.timezone.now", return_value=future):
            self.assertFalse(can_decide(self.peer, purchase))
        with self.assertRaises(PermissionDenied):
            change_role(
                self.admin,
                account=self.member,
                role="vp",
                reason="expired",
                expires_at=timezone.now() - timedelta(days=1),
            )

    def test_temporary_admin_cannot_replace_last_permanent_admin(self):
        change_role(
            self.admin,
            account=self.peer,
            role="admin",
            reason="Cover",
            expires_at=timezone.now() + timedelta(days=1),
        )
        with self.assertRaises(PermissionDenied):
            change_role(self.peer, revoke_id=self.admin.grants.get().pk, reason="end")
        self.assertEqual(AuditEvent.objects.count(), 1)

    def test_grant_and_audit_rollback_together(self):
        with self.assertRaises(RuntimeError), transaction.atomic():
            change_role(self.admin, account=self.member, role="vp", reason="Cover")
            raise RuntimeError
        self.assertFalse(AuditEvent.objects.exists())
        self.assertFalse(roles(self.member))


class RoleDatabaseTests(TransactionTestCase):
    def test_web_login_and_restricted_function_with_actual_roles(self):
        admin, peer, member = members()
        with connect_as("app") as db:
            db.execute("UPDATE accounts_user SET last_login=now() WHERE id=%s", (member.pk,))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                db.execute("UPDATE accounts_user SET is_superuser=true")
            for actor, expected in [(member, False), (admin, True)]:
                self.assertEqual(
                    db.execute(
                        "SELECT public.change_access(%s,%s,'finance',NULL,NULL,'Cover')",
                        (actor.pk, peer.pk),
                    ).fetchone(),
                    (expected,),
                )
        with (
            connect_as("reader") as db,
            self.assertRaises(psycopg.errors.InsufficientPrivilege),
        ):
            db.execute(
                "SELECT public.change_access(%s,%s,'vp',NULL,NULL,'Cover')", (admin.pk, peer.pk)
            )
        self.assertEqual(roles(peer), {Role.FINANCE})

    def test_concurrent_removals_keep_one_admin(self):
        first, second, _ = members()
        change_role(first, account=second, role="admin", reason="Second admin")
        barrier = Barrier(2, timeout=10)

        def remove(actor, target):
            try:
                grant_id = target.grants.get().pk
                barrier.wait()
                change_role(actor, revoke_id=grant_id, reason="End term")
                return True
            except PermissionDenied:
                return False
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = [pool.submit(remove, first, second), pool.submit(remove, second, first)]
            self.assertCountEqual([task.result(timeout=20) for task in tasks], [True, False])
        self.assertEqual(active_grants().count(), 1)
