from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Keep Django's default behaviour with a project-owned identity from migration one."""
