import psycopg
from django.db import connection
from django.test import TestCase

from config.settings import secret


def connect_as(role):
    config = connection.settings_dict
    if config["NAME"] != "test_foundation":
        raise RuntimeError("Permission probes require the disposable database")
    return psycopg.connect(
        host=config["HOST"],
        port=config["PORT"],
        dbname=config["NAME"],
        user=f"foundation_{role}",
        password=secret(role),
        autocommit=True,
    )


class PermissionTests(TestCase):
    def test_app_cannot_forge_migration_state(self):
        with connect_as("app") as db:
            db.execute("SELECT * FROM django_migrations LIMIT 1")
            for statement in (
                "DELETE FROM django_migrations WHERE false",
                "UPDATE django_migrations SET name = name WHERE false",
                "INSERT INTO django_migrations SELECT * FROM django_migrations WHERE false",
                "SELECT nextval('django_migrations_id_seq')",
                "CREATE TABLE forbidden (id integer)",
            ):
                with (
                    self.subTest(statement=statement),
                    self.assertRaises(psycopg.errors.InsufficientPrivilege),
                ):
                    db.execute(statement)

    def test_reader_cannot_access_identity_or_session_data(self):
        with connect_as("reader") as db:
            self.assertEqual(db.execute("SHOW transaction_read_only").fetchone(), ("on",))
            db.execute("SET default_transaction_read_only = off")
            for table in ("accounts_user", "django_session", "django_migrations"):
                with (
                    self.subTest(table=table),
                    self.assertRaises(psycopg.errors.InsufficientPrivilege),
                ):
                    db.execute(f"SELECT * FROM {table} LIMIT 1")

    def test_no_direct_sequence_privileges(self):
        for role in ("app", "reader"):
            with self.subTest(role=role), connect_as(role) as db:
                self.assertEqual(
                    db.execute("""
                    SELECT relname FROM pg_class
                    WHERE relnamespace = 'public'::regnamespace AND relkind = 'S'
                      AND has_sequence_privilege(current_user, oid, 'SELECT,USAGE,UPDATE')
                """).fetchall(),
                    [],
                )
