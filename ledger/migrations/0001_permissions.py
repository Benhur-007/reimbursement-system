from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("sessions", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            """
            REVOKE ALL ON django_migrations FROM foundation_app;
            REVOKE ALL ON SEQUENCE django_migrations_id_seq FROM foundation_app;
            GRANT SELECT ON django_migrations TO foundation_app;
            GRANT SELECT, INSERT, UPDATE, DELETE ON django_session TO foundation_app;
            GRANT SELECT ON accounts_user, accounts_user_groups, accounts_user_user_permissions,
                auth_group, auth_permission, auth_group_permissions, django_content_type
                TO foundation_app;
            REVOKE INSERT, UPDATE, DELETE ON accounts_user, accounts_user_groups,
                accounts_user_user_permissions, auth_group, auth_permission,
                auth_group_permissions, django_content_type FROM foundation_app;
            """,
            # Never restore broad access on rollback.
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
