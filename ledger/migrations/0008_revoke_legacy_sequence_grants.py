from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("ledger", "0007_signed_snapshots_and_single_closure")]

    operations = [
        migrations.RunSQL(
            """
            REVOKE ALL ON SEQUENCE
                public.django_content_type_id_seq,
                public.auth_permission_id_seq,
                public.auth_group_id_seq,
                public.auth_group_permissions_id_seq,
                public.accounts_user_id_seq,
                public.accounts_user_groups_id_seq,
                public.accounts_user_user_permissions_id_seq
            FROM foundation_app;
            """,
            # A downgrade must not restore the old broad permissions.
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
