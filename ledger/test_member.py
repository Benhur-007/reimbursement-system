import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

import psycopg
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, connections

from accounts.test_rehash import web_connection

from .models import AuditEvent, ReceiptFile, Request, RequestStatus, Review, Revision
from .scenarios import PurchaseCase
from .storage import private_path, stage
from .submission import Conflict, submit
from .test_evidence import picture
from .test_permissions import connect_as


def returned(revision, reviewer):
    Review.objects.create(
        revision=revision,
        reviewer=reviewer,
        returned=True,
        member_message="Show the full total.",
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
