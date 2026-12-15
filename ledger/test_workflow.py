import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.db import DatabaseError, connection, connections, transaction
from django.utils import timezone

from accounts.models import User
from accounts.test_rehash import web_connection

from .models import (
    ApprovedExpense,
    AuditEvent,
    Category,
    Decision,
    EventBudget,
    FundingSource,
    Review,
    ReviewFlag,
    Revision,
    RoleGrant,
)
from .submission import Conflict
from .test_evidence import picture
from .test_member import MemberCase


def action(user, row, op, review=None, **data):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT finance_action(%s,%s,%s,%s,%s,%s)",
            [user.pk, row.request_id, row.pk, review, op, json.dumps(data)],
        )
        return cursor.fetchone()[0]


def race(*calls):
    start = Barrier(len(calls))

    def run(call):
        try:
            with web_connection():
                start.wait(timeout=8)
                return call()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(run, calls))


class Workflow(MemberCase):
    def setUp(self):
        super().setUp()
        self.vp = User.objects.create_user("sage")
        for user, role in [(self.other, "finance"), (self.vp, "vp")]:
            RoleGrant.objects.create(account=user, role=role, granted_by=self.owner)
        self.category = Category.objects.create(name="Materials")
        self.send(uploads=[picture()])
        self.row = Revision.objects.get()
        self.details = dict(
            checked=True,
            merchant="Paper Shop",
            date="2026-11-12",
            total=4160,
            subtotal=4000,
            tax=160,
            category=self.category.pk,
            note="Finance only",
        )
        self.approval = dict(
            amount=4160, event_left=50000, fund_left=250000, fund=self.event.default_fund_id
        )

    def ready(self, row):
        self.assertEqual(action(self.vp, row, "forward", **self.details), "ok")
        return Review.objects.get(revision=row).pk

    def test_independent_vp_duplicate_and_atomic_failure(self):
        with web_connection():
            rid = self.ready(self.row)

            def approve():
                return action(self.vp, self.row, "approve", rid, **self.approval)

            self.assertEqual(
                action(self.other, self.row, "approve", rid, **self.approval), "denied"
            )
            with self.assertRaises(DatabaseError), transaction.atomic():
                self.assertEqual(approve(), "ok")
                with connection.cursor() as c:
                    c.execute("SELECT 1/0")
            self.assertFalse(Decision.objects.exists())
            self.assertFalse(ApprovedExpense.objects.exists())
            self.assertEqual(AuditEvent.objects.filter(action="status").count(), 1)
            self.assertEqual(approve(), "ok")
            self.assertEqual(approve(), "stale")
            self.assertEqual(ApprovedExpense.objects.get().approved_cents, 4160)
            self.assertEqual(
                list(
                    AuditEvent.objects.filter(action="status")
                    .order_by("id")
                    .values_list("target_type", flat=True)
                ),
                ["review", "decision"],
            )

    def test_role_self_and_wrong_revision(self):
        RoleGrant.objects.create(account=self.owner, role="vp", granted_by=self.other)
        self.assertEqual(action(self.owner, self.row, "forward", **self.details), "denied")
        rid = self.ready(self.row)
        self.assertEqual(
            action(self.owner, self.row, "approve", rid, **self.approval), "denied"
        )
        self.assertEqual(
            action(self.vp, self.row, "approve", rid + 1, **self.approval), "stale"
        )
        self.vp.grants.update(
            granted_at=timezone.now() - timedelta(days=1), expires_at=timezone.now()
        )
        self.assertEqual(action(self.vp, self.row, "approve", rid, **self.approval), "denied")
        self.vp.grants.update(expires_at=None, revoked_by=self.owner, revoked_at=timezone.now())
        self.assertEqual(action(self.vp, self.row, "approve", rid, **self.approval), "denied")
        self.assertFalse(Decision.objects.exists())

    def test_reject_reopen_correction_and_stale_approval_race(self):
        rid = self.ready(self.row)
        self.assertEqual(action(self.vp, self.row, "reject", rid), "reason")
        self.assertEqual(action(self.vp, self.row, "reject", rid, reason="Outside event"), "ok")
        self.assertEqual(action(self.other, self.row, "reopen", rid, reason="Retry"), "denied")
        self.assertEqual(action(self.vp, self.row, "reopen", rid), "reason")
        self.assertEqual(action(self.vp, self.row, "reopen", rid, reason="Add detail"), "ok")
        result = race(
            lambda: self.send(self.row, uploads=[picture()], key=uuid.uuid4())[1],
            lambda: action(self.vp, self.row, "approve", rid, **self.approval),
        )
        self.assertEqual(result, [True, "stale"])
        self.assertEqual(Decision.objects.get().reason, "Outside event")
        latest = Revision.objects.get(number=2)
        self.assertEqual(action(self.vp, latest, "approve", rid, **self.approval), "stale")
        self.assertEqual(action(self.vp, self.row, "forward", **self.details), "stale")
        new = self.ready(latest)
        self.assertEqual(action(self.vp, latest, "approve", new, **self.approval), "ok")
        with self.assertRaises(Conflict):
            self.send(self.row, uploads=[picture()], key=uuid.uuid4())

    def simultaneous(self, same_event):
        rid = self.ready(self.row)
        second = self.event
        if not same_event:
            second = EventBudget.objects.create(
                name="Another",
                term=self.event.term,
                default_fund=self.event.default_fund,
                limit_cents=50000,
            )
        else:
            # Different source, same event. Use a different claimant to isolate locking.
            self.owner = User.objects.create_user("third")
        self.data["event"] = second
        self.send(uploads=[picture("JPEG")], key=uuid.uuid4())
        other = Revision.objects.exclude(pk=self.row.pk).get()
        rid2 = self.ready(other)
        extra = self.approval.copy()
        if same_event:
            extra["fund"] = FundingSource.objects.create(
                name="Extra", term=second.term, opening_cents=250000
            ).pk
        results = race(
            lambda: action(self.vp, self.row, "approve", rid, **self.approval),
            lambda: action(self.vp, other, "approve", rid2, **extra),
        )
        self.assertCountEqual(results, ["ok", "balance"])
        self.assertEqual(ApprovedExpense.objects.count(), 1)

    def test_shared_event(self):
        self.simultaneous(True)

    def test_shared_fund(self):
        self.simultaneous(False)

    def test_new_similarity_blocks_old_confirmation(self):
        rid = self.ready(self.row)
        self.send(uploads=[picture()], key=uuid.uuid4())
        self.assertEqual(action(self.vp, self.row, "approve", rid, **self.approval), "warnings")
        self.assertFalse(ReviewFlag.objects.exists())
