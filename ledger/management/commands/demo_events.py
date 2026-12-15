from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from ledger.models import AuditAction, AuditEvent, EventBudget, FundingSource


class Command(BaseCommand):
    help = "Provision two fictional events for local member practice."

    @transaction.atomic
    def handle(self, **options):
        operator = User.objects.filter(username="!offline-provisioner", is_active=False).first()
        if not operator:
            raise CommandError("Provision the first administrator before loading demo events.")

        def seed(model, name, **defaults):
            row, new = model.objects.get_or_create(
                name=name, term="Demo 2026", defaults=defaults
            )
            if new:
                AuditEvent.objects.create(
                    actor=operator,
                    action=AuditAction.CATALOG,
                    target_type=model._meta.model_name,
                    target_id=row.pk,
                    reason="Local member practice",
                    new_values={"name": name, "term": row.term},
                )
            return row

        fund = seed(FundingSource, "Club operations", opening_cents=100_000)
        for name in ("Winter workshop", "Welcome social"):
            seed(EventBudget, name, limit_cents=50_000, default_fund=fund)
        self.stdout.write("Demo setup complete. Existing records are unchanged.")
