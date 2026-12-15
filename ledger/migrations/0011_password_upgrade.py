from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("ledger", "0010_private_receipts")]
    operations = [
        migrations.RunSQL(
            r"""
            CREATE FUNCTION public.upgrade_password_hash(
                account bigint, expected_hash text, replacement text
            ) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
            SET search_path = pg_catalog, pg_temp AS $$
            BEGIN
                -- Django 5.2 PBKDF2-SHA256. No plaintext, general reset or downgrade.
                IF replacement IS NULL OR expected_hash IS NULL
                   OR expected_hash LIKE '!%' OR replacement = expected_hash
                   OR replacement !~ '^pbkdf2_sha256\$[1-9][0-9]{6,8}\$[a-zA-Z0-9]{22,}\$[a-zA-Z0-9+/]{43}=$'
                THEN RETURN false; END IF;
                IF split_part(expected_hash, '$', 1) = 'pbkdf2_sha256' THEN
                    IF split_part(expected_hash, '$', 2)::bigint > split_part(replacement, '$', 2)::bigint
                       OR (split_part(expected_hash, '$', 2) = split_part(replacement, '$', 2)
                           AND length(split_part(expected_hash, '$', 3)) >= 22)
                    THEN RETURN false; END IF;
                END IF;
                UPDATE public.accounts_user SET password = replacement
                 WHERE id = account AND is_active AND password = expected_hash;
                RETURN FOUND;
            END $$;
            REVOKE ALL ON FUNCTION public.upgrade_password_hash FROM PUBLIC;
            GRANT EXECUTE ON FUNCTION public.upgrade_password_hash TO foundation_rehash;
            """,
            "DROP FUNCTION public.upgrade_password_hash;",
        ),
    ]
