from asgiref.sync import sync_to_async
from django.contrib.auth.hashers import make_password, verify_password
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower

from .rehash import upgrade_hash


class User(AbstractUser):
    def check_password(self, raw_password):
        valid, outdated = verify_password(raw_password, self.password)
        if not valid or not outdated or not self.is_active or self._state.adding:
            return valid

        # A concurrent reset must win. Do not establish a session on a stale hash.
        replacement = make_password(raw_password)
        if not upgrade_hash(self._state.db, self.pk, self.password, replacement):
            return False
        self.password = replacement
        return True

    async def acheck_password(self, raw_password):
        return await sync_to_async(self.check_password)(raw_password)

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                Lower("email"), condition=~models.Q(email=""), name="unique_supplied_email"
            ),
        ]
