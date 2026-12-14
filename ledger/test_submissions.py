import uuid

import psycopg
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.test import TransactionTestCase

from accounts.models import User

from .models import (
    AccessLog,
    AuditEvent,
    EventBudget,
    FundingSource,
    ReceiptFile,
    ReceiptImage,
    Request,
    Revision,
)
from .test_permissions import connect_as


class SubmissionTests(TransactionTestCase):
    """Use real commits so PostgreSQL checks the deferred evidence constraints."""

    def setUp(self):
        self.owner = User.objects.create_user("lin", email="lin@example.test")
        self.other = User.objects.create_user("wren", email="wren@example.test")
        fund = FundingSource.objects.create(
            name="Student Activities", term="Fall 2026", opening_cents=250_000
        )
        self.event = EventBudget.objects.create(
            name="Lantern Workshop", term=fund.term, limit_cents=50_000, default_fund=fund
        )

    @transaction.atomic
    def purchase(self, amount=10_000, *, request=None, images=(None,), **overrides):
        if request is None:
            request = Request.objects.create(owner=self.owner)
        values = dict(
            request=request,
            owner=request.owner,
            number=request.revisions.count() + 1,
            submission_key=uuid.uuid4(),
            event=self.event,
            contact=request.owner.email,
            purpose="Paper lantern kits",
            requested_cents=amount,
            image_count=len(images),
        )
        revision = Revision.objects.create(**(values | overrides))
        for index, existing in enumerate(images, 1):
            ReceiptImage.objects.create(
                revision=revision,
                position=index,
                file=existing or ReceiptFile.objects.create(request=request),
            )
        return revision

    def test_original_two_purchases_total_without_multiplying_images(self):
        self.purchase(4_160, images=(None, None), purpose="Workshop name cards")
        self.purchase(21_248)
        self.assertEqual(ReceiptImage.objects.count(), 3)
        self.assertEqual(
            Revision.objects.aggregate(total=Sum("requested_cents"))["total"], 25_408
        )

    def test_correction_preserves_previous_amount_and_image_order(self):
        original = self.purchase(9_500, images=(None, None))
        front, back = [image.file for image in original.images.all()]
        current = self.purchase(request=original.request, images=(front, None))
        self.purchase(4_000, purpose="Print workshop guides")
        self.assertEqual(current.number, 2)
        self.assertEqual(original.images.last().file, back)
        self.assertNotEqual(current.images.last().file, back)
        self.assertEqual(current.images.first().file, front)
        self.assertEqual(original.request.revisions.get(number=1).requested_cents, 9_500)
        latest = Revision.objects.order_by("request", "-number").distinct("request")
        self.assertEqual(sum(row.requested_cents for row in latest), 14_000)

    def test_missing_evidence_rolls_back_entire_purchase(self):
        for images, expected in (((), 0), ((), 1), ((None,), 2)):
            with self.assertRaises(IntegrityError):
                self.purchase(images=images, image_count=expected)
        with self.assertRaises(IntegrityError):
            Request.objects.create(owner=self.owner)
        for table in (Request, Revision, ReceiptFile, ReceiptImage):
            self.assertFalse(table.objects.exists())

    def test_retry_ownership_and_revision_number(self):
        original = self.purchase()
        with self.assertRaises(IntegrityError):
            self.purchase(submission_key=original.submission_key)
        for invalid in (
            {"owner": self.other},
            {"number": 1},
            {"number": 3},
            {"submission_key": original.submission_key},
        ):
            with self.assertRaises(IntegrityError):
                self.purchase(request=original.request, **invalid)
        self.assertEqual(Request.objects.count(), 1)
        self.assertEqual(Revision.objects.count(), 1)
        self.owner = self.other
        self.purchase(submission_key=original.submission_key)

    def test_cross_request_reuse_duplicate_file_and_late_image_denied(self):
        original = self.purchase()
        file = original.images.get().file
        with self.assertRaises(IntegrityError):
            self.purchase(images=(file,))
        with self.assertRaises(IntegrityError):
            self.purchase(request=original.request, images=(file, file))
        with self.assertRaises(IntegrityError), transaction.atomic():
            ReceiptImage.objects.create(
                revision=original,
                position=2,
                file=ReceiptFile.objects.create(request=original.request),
            )
        self.assertEqual(ReceiptFile.objects.count(), 1)

    def test_nonpositive_or_incomplete_submission_fails(self):
        for invalid in (
            {"requested_cents": 0},
            {"requested_cents": -1},
            {"contact": ""},
            {"purpose": " "},
        ):
            with self.assertRaises(IntegrityError):
                self.purchase(**invalid)
        self.assertFalse(Request.objects.exists())

    def test_reader_can_trace_amounts_but_not_contact_keys_or_logs(self):
        revision = self.purchase()
        with connect_as("reader") as db:
            db.execute("SET default_transaction_read_only = off")
            self.assertEqual(
                db.execute(
                    "SELECT requested_cents FROM ledger_revision WHERE id = %s", (revision.pk,)
                ).fetchone(),
                (10_000,),
            )
            for statement in (
                "SELECT contact FROM ledger_revision",
                "SELECT submission_key FROM ledger_revision",
                "SELECT storage_key FROM ledger_receiptfile",
                "SELECT * FROM ledger_auditevent",
                "SELECT * FROM ledger_accesslog",
                "DELETE FROM ledger_request",
            ):
                with (
                    self.subTest(statement=statement),
                    self.assertRaises(psycopg.errors.InsufficientPrivilege),
                ):
                    db.execute(statement)

    def test_runtime_can_append_history_but_not_rewrite_it_or_evidence(self):
        revision = self.purchase()
        with connect_as("app") as db:
            db.execute(
                """
                INSERT INTO ledger_auditevent
                    (occurred_at, actor_id, request_id, action, target_type,
                     target_id, reason, old_values, new_values)
                VALUES (now(), %s, %s, 'submit', 'revision', %s, '', '{}', '{"number":1}')
                """,
                (self.owner.pk, revision.request_id, revision.pk),
            )
            db.execute(
                """
                INSERT INTO ledger_accesslog (occurred_at, actor_id, allowed)
                VALUES (now(), %s, false)
                """,
                (self.other.pk,),
            )
            for table in (
                "auditevent",
                "accesslog",
                "revision",
                "receiptimage",
                "receiptfile",
                "request",
            ):
                db.execute(f"SELECT id FROM ledger_{table}")
                for action in (
                    "UPDATE ledger_{} SET id=id",
                    "DELETE FROM ledger_{}",
                    "TRUNCATE ledger_{}",
                ):
                    with (
                        self.subTest(table=table, action=action),
                        self.assertRaises(psycopg.errors.InsufficientPrivilege),
                    ):
                        db.execute(action.format(table))
        self.assertEqual(AuditEvent.objects.get().new_values, {"number": 1})
        self.assertIsNone(AccessLog.objects.get().request_id)
        with self.assertRaises(IntegrityError):
            AccessLog.objects.create(actor=self.other, allowed=False, request=revision.request)
