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
        expected = {"accounts_user", "django_session", "ledger_auditevent", "ledger_accesslog"}
        if {name for (name,) in writable} != (expected if role == "app" else set()):
            raise RuntimeError(f"Unexpected writable tables for {role}")

        if role == "app":
            db.execute("SELECT 1 FROM django_migrations LIMIT 0")
            for table in ("ledger_auditevent", "ledger_accesslog"):
                safe = db.execute(
                    """SELECT has_table_privilege(current_user, %s, 'INSERT')
                       AND NOT has_any_column_privilege(current_user, %s, 'UPDATE')
                       AND NOT has_table_privilege(current_user, %s, 'DELETE,TRUNCATE')""",
                    (table, table, table),
                ).fetchone()[0]
                if not safe:
                    raise RuntimeError(f"Unsafe history permissions on {table}")
        else:
            db.execute("SELECT requested_cents FROM ledger_revision LIMIT 0")
            db.execute("SELECT actual_cents FROM ledger_groupitem LIMIT 0")
        print(f"Verified socket and write permissions for foundation_{role}")


if __name__ == "__main__":
    check_role("app")
    check_role("reader")
