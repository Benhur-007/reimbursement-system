from datetime import timedelta
from decimal import Decimal

import psycopg
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from accounts.models import User

from .models import Category, EventBudget, FundingSource, Role, RoleGrant
from .test_permissions import connect_as


class CatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.fund = FundingSource.objects.create(
            name="Harbour Club", term="Fall 2026", opening_cents=100_000
        )
        cls.event = EventBudget.objects.create(
            name="Autumn Mixer", term=cls.fund.term, default_fund=cls.fund, limit_cents=30_000
        )

    def test_valid_zero_and_rejected_negative_amounts(self):
        for record, field in ((self.fund, "opening_cents"), (self.event, "limit_cents")):
            rows = type(record).objects.filter(pk=record.pk)
            with self.assertRaises(IntegrityError), transaction.atomic():
                rows.update(**{field: -1})
            for invalid in (1.99, Decimal("2.4"), "2.01", True):
                with self.assertRaises(ValidationError), transaction.atomic():
                    rows.update(**{field: invalid})
            self.assertEqual(rows.update(**{field: 0}), 1)

    def test_event_term_and_historical_fund(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            EventBudget.objects.filter(pk=self.event.pk).update(term="Spring 2027")
        with self.assertRaises(ProtectedError):
            self.fund.delete()
        self.fund.active = False
        self.fund.save()
        self.assertEqual(EventBudget.objects.get().default_fund, self.fund)

    def test_categories_and_term_names(self):
        Category.objects.create(name="Printing", active=False)
        for name in ("printing", "  "):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Category.objects.create(name=name)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FundingSource.objects.create(
                name="harbour club", term=self.fund.term, opening_cents=0
            )
        FundingSource.objects.create(name=self.fund.name, term="Spring 2027", opening_cents=0)

    def test_supplied_emails_unique(self):
        User.objects.create_user("robin", email="robin@example.test")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("oak", email="Robin@example.test")

    def test_role_integrity(self):
        admin = User.objects.create_user("hazel")
        reviewer = User.objects.create_user("cedar")
        grant = dict(account=reviewer, granted_by=admin, role=Role.FINANCE)
        for invalid in (
            {"granted_by": reviewer},
            {"role": "owner"},
            {"revoked_by": admin},
            {"revoked_at": timezone.now()},
            {"expires_at": timezone.now() - timedelta(days=1)},
        ):
            with self.assertRaises(IntegrityError), transaction.atomic():
                RoleGrant.objects.create(**(grant | invalid))
        RoleGrant.objects.create(**grant)
        with self.assertRaises(IntegrityError), transaction.atomic():
            RoleGrant.objects.create(**grant)

    def test_catalog_read_only_and_roles_locked(self):
        for role in ("reader", "app"):
            with connect_as(role) as db:
                db.execute("SET default_transaction_read_only = off")
                db.execute("SELECT * FROM ledger_eventbudget LIMIT 1")
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    db.execute("UPDATE ledger_eventbudget SET limit_cents = 1")
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    db.execute("INSERT INTO ledger_rolegrant DEFAULT VALUES")
