from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase


class FoundationDatabaseTests(TestCase):
    def test_database_is_disposable_and_cannot_connect_to_development(self):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT current_database(), current_user,
                       has_database_privilege(current_user, 'foundation_dev', 'CONNECT')
                """)
            self.assertEqual(cursor.fetchone(), ("test_foundation", "foundation_tester", False))

    def test_account_round_trip_has_no_privileges(self):
        users = get_user_model().objects
        account = users.create_user(username="fictional-member")
        saved = users.get(pk=account.pk)
        self.assertFalse(saved.is_staff)
        self.assertFalse(saved.is_superuser)
        self.assertFalse(saved.has_usable_password())
