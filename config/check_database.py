"""Read-only local verification. The test database has a different schema owner."""

import psycopg

from .settings import LOCAL, secret


def check_role(role):
    with psycopg.connect(
        host=str(LOCAL / "socket"),
        port=5432,
        user=f"foundation_{role}",
        password=secret(role),
        dbname="foundation_dev",
        connect_timeout=3,
    ) as db:
        db.execute("SET TRANSACTION READ ONLY")
        private = db.execute("""
            SELECT inet_server_addr() IS NULL AND current_setting('listen_addresses') = ''
                AND NOT has_schema_privilege(current_user, 'public', 'CREATE')
                AND NOT has_database_privilege(current_user, current_database(), 'CREATE,TEMP')
            """).fetchone()[0]
        if not private:
            raise RuntimeError(f"Check socket isolation and {role} permissions")

        sequences = db.execute("""
            SELECT relname FROM pg_class
            WHERE relnamespace = 'public'::regnamespace AND relkind = 'S'
              AND has_sequence_privilege(current_user, oid, 'USAGE,SELECT,UPDATE')
            """).fetchall()
        if sequences:
            raise RuntimeError(f"Unexpected sequence access for {role}: {sequences}")

        writable = db.execute("""
            SELECT relname FROM pg_class
            WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
              AND (has_any_column_privilege(current_user, oid, 'UPDATE,INSERT')
                   OR has_table_privilege(current_user, oid, 'DELETE,TRUNCATE'))
            """).fetchall()
        expected = {
            "ledger_receiptfile",
            "accounts_user",
            "django_session",
            "ledger_auditevent",
            "ledger_accesslog",
            "ledger_analysisattempt",
        }
        if {name for (name,) in writable} != (expected if role == "app" else set()):
            raise RuntimeError(f"Unexpected writable tables for {role}")

        may_upgrade, may_grant, may_submit = db.execute("""
            SELECT has_function_privilege(current_user,
                     'public.upgrade_password_hash(bigint,text,text)', 'EXECUTE'),
                   has_function_privilege(current_user,
                     'public.change_access(bigint,bigint,text,timestamptz,bigint,text)', 'EXECUTE'),
                   has_function_privilege(current_user,
                     'public.submit_purchase(bigint,uuid,bigint,bigint,bigint,text,text,bigint,bigint[])',
                     'EXECUTE')
        """).fetchone()
        if (may_upgrade, may_grant, may_submit) != (
            role == "rehash",
            role == "app",
            role == "app",
        ):
            raise RuntimeError(f"Unexpected function permissions for {role}")

        for signature in (
            "record_payment(bigint,bigint,bigint,text,jsonb)",
            "finance_action(bigint,bigint,bigint,bigint,text,jsonb)",
            "finance_catalog(bigint,text,bigint,jsonb,jsonb)",
            "finance_warnings(bigint,bigint,bigint,bigint)",
            "finance_authority(bigint,boolean)",
        ):
            allowed = db.execute(
                "SELECT has_function_privilege(current_user, %s, 'EXECUTE')", (signature,)
            ).fetchone()[0]
            if allowed != (role == "app" and not signature.startswith("finance_authority")):
                raise RuntimeError(f"Unexpected access to {signature} for {role}")

        if role == "app":
            changes = db.execute("""
                SELECT table_name, column_name, privilege_type
                FROM information_schema.column_privileges
                WHERE table_schema='public' AND grantee=current_user
                  AND table_name IN ('accounts_user','ledger_receiptfile')
                  AND privilege_type IN ('INSERT','UPDATE')
            """).fetchall()
            allowed = {
                ("ledger_receiptfile", column, "INSERT")
                for column in ("storage_key", "staged_by_id", "digest", "image_format")
            }
            allowed.add(("accounts_user", "last_login", "UPDATE"))
            if set(changes) != allowed:
                raise RuntimeError("Unexpected account or receipt column grants")
            db.execute("SELECT 1 FROM django_migrations LIMIT 0")
            for table in ("ledger_auditevent", "ledger_accesslog", "ledger_analysisattempt"):
                safe = db.execute(
                    """SELECT has_table_privilege(current_user, %s, 'INSERT')
                       AND NOT has_any_column_privilege(current_user, %s, 'UPDATE')
                       AND NOT has_table_privilege(current_user, %s, 'DELETE,TRUNCATE')""",
                    (table, table, table),
                ).fetchone()[0]
                if not safe:
                    raise RuntimeError(f"Unsafe history permissions on {table}")
        elif role == "rehash":
            readable = db.execute("""
                SELECT relname FROM pg_class
                WHERE relnamespace='public'::regnamespace AND relkind='r'
                AND has_any_column_privilege(current_user, oid, 'SELECT')
            """).fetchall()
            if readable:
                raise RuntimeError("Password upgrade login can read application data")
        else:
            db.execute("SELECT requested_cents FROM ledger_revision LIMIT 0")
            db.execute("SELECT actual_cents FROM ledger_groupitem LIMIT 0")
        print(f"Verified socket and write permissions for foundation_{role}")


if __name__ == "__main__":
    check_role("app")
    check_role("reader")
    check_role("rehash")
