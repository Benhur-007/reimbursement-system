from getpass import getpass

from django.contrib.auth.forms import UserCreationForm
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, connection, transaction

from accounts.models import User
from ledger.models import AuditAction, AuditEvent, Role, RoleGrant


class MemberForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")


class Command(BaseCommand):
    help = "Create a fictional member locally. Use --first-admin only for initial setup."

    def add_arguments(self, parser):
        for name in ("username", "first_name", "last_name", "email"):
            parser.add_argument(name)
        parser.add_argument("--first-admin", action="store_true")

    def handle(self, **options):
        form = MemberForm(
            {
                **options,
                "password1": getpass("New password: "),
                "password2": getpass("Confirm password: "),
            }
        )
        for field in ("first_name", "last_name", "email"):
            form.fields[field].required = True
        if not form.is_valid():
            raise CommandError(form.errors.as_text())
        try:
            with transaction.atomic():
                user = form.save()
                if options["first_admin"]:
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT pg_advisory_xact_lock(362, 2)")
                    if RoleGrant.objects.filter(role=Role.ADMIN).exists():
                        raise CommandError("Administrator bootstrap already used.")
                    # A distinct, disabled identity records the offline operator.
                    operator = User.objects.create_user("!offline-provisioner", is_active=False)
                    grant = RoleGrant.objects.create(
                        account=user, role=Role.ADMIN, granted_by=operator
                    )
                    AuditEvent.objects.create(
                        actor=operator,
                        action=AuditAction.GRANT,
                        target_type="role_grant",
                        target_id=grant.pk,
                        reason="Initial administrator",
                        new_values={"role": Role.ADMIN, "account_id": user.pk},
                    )
        except IntegrityError as exc:
            raise CommandError(
                "Account already exists or conflicts with another account."
            ) from exc
        self.stdout.write("Account created.")
