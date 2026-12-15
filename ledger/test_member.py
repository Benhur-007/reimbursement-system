import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

import psycopg
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import DatabaseError, connection, connections

from accounts.models import User
from accounts.test_rehash import web_connection

from .models import (
    AuditEvent,
    EventBudget,
    ReceiptFile,
    Request,
    RequestStatus,
    Review,
    Revision,
)
from .scenarios import PurchaseCase
from .storage import private_path, stage
from .submission import Conflict, submit
from .test_evidence import picture
from .test_permissions import connect_as


def returned(revision, reviewer, message="Show the full total."):
    Review.objects.create(
        revision=revision,
        reviewer=reviewer,
        returned=True,
        member_message=message,
        private_note="Never shared with claimant",
    )
    Request.objects.filter(pk=revision.request_id).update(status=RequestStatus.CORRECTION)


class MemberCase(PurchaseCase):
    def setUp(self):
        super().setUp()
        directory = self.enterContext(TemporaryDirectory())
        self.root = Path(directory) / "private"
        self.enterContext(self.settings(PRIVATE_RECEIPTS=self.root))
        self.data = dict(
            event=self.event, amount=4160, contact=self.owner.email, purpose="Art supplies"
        )
        self.key = uuid.uuid4()

    def send(self, previous=None, selected=(), uploads=(), key=None):
        return submit(
            self.owner, previous, key or self.key, self.data, list(map(str, selected)), uploads
        )


class SubmissionTests(MemberCase):
    def test_practice_setup_is_offline_and_repeatable(self):
        with self.assertRaises(CommandError):
            call_command("demo_events")
        User.objects.create_user("!offline-provisioner", is_active=False)
        for _ in range(2):
            call_command("demo_events")
        self.assertEqual(EventBudget.objects.filter(term="Demo 2026").count(), 2)
        self.assertEqual(AuditEvent.objects.filter(action="catalog").count(), 3)

    def test_restricted_identity_and_prior_evidence(self):
        with web_connection():
            stage(self.owner, [picture()])
            original = ReceiptFile.objects.get()
            pk, created = self.send(selected=[original.pk], uploads=[picture("JPEG")])
            self.assertTrue(created)
            self.assertEqual(
                self.send(selected=[original.pk], uploads=[picture("JPEG")]), (pk, False)
            )
            first = Revision.objects.get()
        returned(first, self.other)
        self.key = uuid.uuid4()
        self.data["amount"] = 4000
        with web_connection():
            self.assertEqual(self.send(first, [original.pk], [picture()]), (pk, True))
        self.assertEqual(Request.objects.get().status, "submitted")
        self.assertEqual(first.images.count(), 2)
        self.assertEqual(original.receiptimage_set.count(), 2)
        self.assertEqual(ReceiptFile.objects.count(), 3)
        audit = AuditEvent.objects.get(action="correct")
        self.assertEqual(audit.old_values["requested_cents"], 4160)
        self.assertEqual(audit.new_values["requested_cents"], 4000)
        self.assertNotIn(self.owner.email, str(audit.new_values))

    def test_function_rejects_foreign_stage_and_inactive_actor(self):
        stage(self.other, [picture()])
        file = ReceiptFile.objects.get()
        with connect_as("app") as db:
            sql = "SELECT public.submit_purchase(%s,%s,NULL,NULL,%s,'Test','a@example.test',1,%s::bigint[])"
            for user in (self.owner, self.other):
                if user == self.other:
                    user.is_active = False
                    user.save()
                self.assertEqual(
                    db.execute(sql, (user.pk, self.key, self.event.pk, [file.pk])).fetchone(),
                    (None,),
                )
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                db.execute("UPDATE ledger_request SET status='approved'")
        self.assertFalse(Request.objects.exists())

    def test_combined_limit_digest_count_and_reuse(self):
        stage(self.owner, [picture() for _ in range(4)])
        files = list(ReceiptFile.objects.all())
        ids = [f.pk for f in files]
        with (
            patch("ledger.submission.read_verified", return_value=b"x" * 4_000_000),
            self.assertRaises(ValidationError),
        ):
            self.send(selected=ids)
        for selected in ([ids[0]] * 2, ids + [123, 124], [999999]):
            with self.assertRaises(ValidationError):
                self.send(selected=selected)
        private_path(files[0].storage_key).write_bytes(b"modified")
        with self.assertRaises(ValidationError):
            self.send(selected=ids)
        self.assertFalse(Request.objects.exists())
        self.send(selected=ids[1:])
        with self.assertRaises(ValidationError):
            self.send(selected=ids[1:], key=uuid.uuid4())

    def test_failed_commit_preserves_private_stage(self):
        stage(self.owner, [picture()])
        file = ReceiptFile.objects.get()
        with (
            patch.object(connection, "commit", side_effect=DatabaseError("failed")),
            self.assertRaises(DatabaseError),
        ):
            self.send(selected=[file.pk], uploads=[picture()])
        self.assertEqual(list(self.root.iterdir()), [private_path(file.storage_key)])
        self.assertEqual(ReceiptFile.objects.get().staged_by, self.owner)
        self.assertFalse(Request.objects.exists())
        self.assertFalse(AuditEvent.objects.exists())
        self.assertTrue(self.send(selected=[file.pk])[1])

    def race(self, *actions):
        barrier = Barrier(2)

        def run(action):
            try:
                barrier.wait(timeout=5)
                return action()
            except Conflict, ValidationError:
                return None
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(run, actions))

    def test_simultaneous_retry_and_competing_corrections(self):
        def create():
            return self.send(uploads=[picture()])

        results = self.race(create, create)
        self.assertCountEqual(results, [(Request.objects.get().pk, v) for v in (True, False)])
        self.assertEqual(ReceiptFile.objects.count(), 1)
        first = Revision.objects.get()
        returned(first, self.other)

        def correct():
            return self.send(first, uploads=[picture()], key=uuid.uuid4())

        self.assertCountEqual(self.race(correct, correct), [(first.request_id, True), None])
        self.assertEqual(Revision.objects.count(), 2)
        self.assertEqual(AuditEvent.objects.count(), 2)
        self.assertEqual(len(list(self.root.iterdir())), 2)

    def test_competing_purchases_same_stage(self):
        stage(self.owner, [picture()])
        file = ReceiptFile.objects.get()

        def create():
            return self.send(selected=[file.pk], key=uuid.uuid4())

        self.assertEqual(self.race(create, create).count(None), 1)
        self.assertEqual(Request.objects.count(), 1)


class MemberPageTests(MemberCase):
    url = "/purchases/new/"

    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner)
        self.fields = dict(
            event=self.event.pk,
            amount="41.60",
            purpose="Art supplies",
            contact="payee@example.test",
            ticket=self.client.get(self.url).context["ticket"],
        )

    def create(self):
        response = self.client.post(
            self.url, dict(self.fields, images=[picture(), picture("JPEG")])
        )
        self.assertEqual(response.status_code, 302)
        row = Revision.objects.get()
        self.detail = response.url
        self.correct = self.detail + "correct/"
        return row

    def test_independent_purchases_and_retry(self):
        with web_connection():
            first = self.client.post(
                self.url, dict(self.fields, images=picture(), action="another"), follow=True
            )
            self.assertContains(first, "submitted for review")
            form = first.context["form"]
            self.assertEqual(form["event"].value(), self.event.pk)
            self.assertEqual(form["contact"].value(), self.fields["contact"])
            self.assertIsNone(form["purpose"].value())
            self.assertIsNone(form["amount"].value())
            self.assertNotEqual(first.context["ticket"], self.fields["ticket"])
            self.assertFalse(first.context["selected"])
            retry = self.client.post(self.url, dict(self.fields, images=picture()), follow=True)
            self.assertContains(retry, "already saved")
            second = dict(
                self.fields,
                amount="212.48",
                purpose="Room hire",
                ticket=first.context["ticket"],
            )
            self.assertEqual(self.client.post(self.url, second).status_code, 400)
            self.assertEqual(Request.objects.count(), 1)
            stage(self.owner, [picture()])
            second.update(evidence=[ReceiptFile.objects.get(staged_by=self.owner).pk])
            self.assertEqual(self.client.post(self.url, second).status_code, 302)
            self.assertContains(self.client.get("/account/"), "$254.08")
            self.assertEqual(ReceiptFile.objects.count(), 2)

    def test_return_replace_history_and_stale_forms(self):
        row = self.create()
        self.assertEqual(self.client.get(self.correct).status_code, 409)
        returned(row, self.other)
        with web_connection():
            before = self.client.get(self.correct)
            self.assertContains(before, "Show the full total.")
            self.assertNotContains(before, "Never shared")
            stale = self.client.get(self.correct).context["ticket"]
            saved = dict(
                self.fields,
                ticket=before.context["ticket"],
                amount="38.99",
                evidence=[row.images.first().file_id],
            )
            self.assertRedirects(
                self.client.post(self.correct, dict(saved, images=picture())), self.detail
            )
            self.assertRedirects(self.client.post(self.correct, saved), self.detail)
            self.assertEqual(
                self.client.post(self.correct, dict(saved, ticket=stale)).status_code, 409
            )
            page = self.client.get(self.detail)
            for value in (
                "Revision 1",
                "Revision 2",
                "$41.60",
                "$38.99",
                "Resubmitted",
                "Show the full total.",
            ):
                self.assertContains(page, value)
            self.assertNotContains(page, "Never shared")
            self.assertNotContains(self.client.get("/account/"), "$41.60")
            for image in row.images.all():
                self.assertEqual(
                    self.client.get(f"/receipts/{image.file_id}/").status_code, 200
                )
        latest = Revision.objects.get(number=2)
        returned(latest, self.other)
        self.assertEqual(
            self.client.post(self.correct, dict(saved, ticket=stale)).status_code, 409
        )
        self.assertEqual(Revision.objects.count(), 2)
        self.assertEqual(Review.objects.count(), 2)

    def test_foreign_and_manipulated_requests(self):
        from django.test import Client

        from .models import Role, RoleGrant

        row = self.create()
        returned(row, self.other)
        token = self.client.get(self.correct).context["ticket"]
        self.assertEqual(self.client.post(self.correct, self.fields).status_code, 409)
        self.assertEqual(
            self.client.post(self.url, dict(self.fields, ticket=token)).status_code, 409
        )
        stage(self.owner, [picture()])
        foreign = ReceiptFile.objects.get(staged_by=self.owner)
        RoleGrant.objects.create(account=self.other, role=Role.VP, granted_by=self.owner)
        self.client.force_login(self.other)
        for url in (self.detail, self.correct, self.url + f"?after={row.request_id}"):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(
            self.client.post(self.correct, dict(self.fields, ticket=token)).status_code, 404
        )
        self.assertNotContains(self.client.get("/account/"), "Art supplies")
        self.assertEqual(self.client.post(self.url, self.fields).status_code, 409)
        own = self.client.get(self.url).context["ticket"]
        for evidence in (foreign.pk, row.images.first().file_id, 2**64, "bad"):
            invalid = dict(self.fields, ticket=own, evidence=[evidence])
            self.assertEqual(self.client.post(self.url, invalid).status_code, 400)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.owner)
        self.assertEqual(csrf.post(self.correct, {"ticket": token}).status_code, 403)
        self.client.logout()
        for url in (self.url, self.correct, self.detail):
            self.assertEqual(self.client.get(url).status_code, 302)
            self.assertEqual(self.client.post(url, self.fields).status_code, 302)
        self.assertEqual(Revision.objects.count(), 1)

    def test_invalid_and_failed_save_keep_fields(self):
        for amount in ("0", "-1", "1.001", "1e3", "92233720368547758.08"):
            self.assertEqual(
                self.client.post(
                    self.url, dict(self.fields, images=picture(), amount=amount)
                ).status_code,
                400,
            )
        self.event.active = False
        self.event.save()
        self.assertEqual(
            self.client.post(self.url, dict(self.fields, images=picture())).status_code, 400
        )
        self.event.active = True
        self.event.save()
        bad = picture()
        bad.write(b"invalid")
        page = self.client.post(self.url, dict(self.fields, images=bad))
        self.assertContains(page, "Art supplies", status_code=400)
        with patch("ledger.storage.os.fsync", side_effect=OSError("disk full")):
            page = self.client.post(self.url, dict(self.fields, images=picture()))
        self.assertContains(page, "We couldn’t confirm the save", status_code=503)
        self.assertNotContains(page, "disk full", status_code=503)
        self.assertEqual(page.context["ticket"], self.fields["ticket"])
        self.assertFalse(Request.objects.exists())
        self.create()

    def test_positions_follow_revision_even_when_file_numbers_differ(self):
        stage(self.other, [picture(), picture()])
        row = self.create()
        first, second = row.images.all()
        self.assertGreater(first.file_id, 2)
        returned(row, self.other)
        edit = self.client.get(self.correct)
        self.assertContains(edit, "Keep image 1 · PNG")
        self.assertContains(edit, "Keep image 2 · JPEG")

        def check_links(page, image, number, position):
            name = f"Request R-{row.request_id}, revision {number}, download image {position}"
            url = f"/receipts/images/{image.pk}/"
            self.assertContains(page, f'href="{url}" aria-label="{name}"')
            response = self.client.get(url)
            self.assertIn(
                f"R-{row.request_id}-revision-{number}-image-{position}.",
                response["Content-Disposition"],
            )
            self.assertEqual(
                response.content, self.client.get(f"/receipts/{image.file_id}/").content
            )

        for page in (edit, self.client.get(self.detail), self.client.get("/receipts/")):
            check_links(page, second, 1, 2)
        self.client.post(
            self.correct,
            dict(
                self.fields,
                ticket=edit.context["ticket"],
                evidence=[second.file_id],
                images=picture(),
            ),
        )
        kept = Revision.objects.get(number=2).images.first()
        self.assertEqual(kept.file_id, second.file_id)
        page = self.client.get(self.detail)
        check_links(page, second, 1, 2)
        check_links(page, kept, 2, 1)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/receipts/images/{kept.pk}/").status_code, 404)
