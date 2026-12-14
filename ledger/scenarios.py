"""Fictional PostgreSQL test records. No development data or receipt contents."""

import uuid

from django.db import transaction
from django.test import TransactionTestCase

from accounts.models import User

from .models import EventBudget, FundingSource, ReceiptFile, ReceiptImage, Request, Revision


class PurchaseCase(TransactionTestCase):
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
