"""Only a verified login with an outdated hash needs this one-purpose connection."""

import logging

import psycopg
from django.db import connections

from config.settings import secret

logger = logging.getLogger(__name__)


def upgrade_hash(alias, account_id, expected, replacement):
    config = connections[alias].settings_dict
    try:
        with psycopg.connect(
            host=config["HOST"],
            port=config["PORT"],
            dbname=config["NAME"],
            user="foundation_rehash",
            password=secret("rehash"),
            connect_timeout=3,
            options="-c statement_timeout=3000",
        ) as db:
            return db.execute(
                "SELECT public.upgrade_password_hash(%s, %s, %s)",
                (account_id, expected, replacement),
            ).fetchone()[0]
    except OSError, psycopg.Error:
        logger.error("Password upgrade unavailable. Check local setup and migrations.")
        return False
