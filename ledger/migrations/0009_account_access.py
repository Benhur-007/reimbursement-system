from django.db import migrations


# Only this fixed operation can write role history from the web connection.
SQL = r"""
GRANT UPDATE (last_login) ON accounts_user TO foundation_app;

CREATE FUNCTION public.change_access(
    actor bigint, recipient bigint, privilege text, expiry timestamptz,
    revoke_id bigint, explanation text
) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    stamp timestamptz;
    entry public.ledger_rolegrant%ROWTYPE;
    previous jsonb := '{}';
    operation text;
BEGIN
    -- Serialize even changes affecting different administrators.
    PERFORM pg_advisory_xact_lock(362, 2);
    stamp := clock_timestamp();
    IF explanation IS NULL OR explanation !~ '\S' OR NOT EXISTS (
        SELECT FROM public.ledger_rolegrant g JOIN public.accounts_user u ON u.id=g.account_id
        WHERE g.account_id=actor AND u.is_active AND g.role='admin'
          AND g.revoked_at IS NULL AND g.granted_at <= stamp
          AND (g.expires_at IS NULL OR g.expires_at > stamp)
    ) THEN RETURN false; END IF;

    IF revoke_id IS NULL THEN
        IF actor=recipient OR privilege IS NULL OR privilege NOT IN ('finance','vp','admin')
           OR expiry <= stamp OR NOT EXISTS (
               SELECT FROM public.accounts_user WHERE id=recipient AND is_active
           ) OR EXISTS (
               SELECT FROM public.ledger_rolegrant WHERE account_id=recipient AND role=privilege
               AND revoked_at IS NULL AND (expires_at IS NULL OR expires_at > stamp)
           ) THEN RETURN false; END IF;
        INSERT INTO public.ledger_rolegrant
            (account_id, role, granted_by_id, granted_at, expires_at)
            VALUES (recipient, privilege, actor, stamp, expiry) RETURNING * INTO entry;
        operation := 'grant';
    ELSE
        SELECT * INTO entry FROM public.ledger_rolegrant
        WHERE id=revoke_id AND revoked_at IS NULL AND granted_at <= stamp
            AND (expires_at IS NULL OR expires_at > stamp);
        IF NOT FOUND THEN RETURN false; END IF;
        -- A temporary replacement cannot guarantee continuity.
        IF entry.role='admin' AND NOT EXISTS (
            SELECT FROM public.ledger_rolegrant g JOIN public.accounts_user u ON u.id=g.account_id
            WHERE g.id<>entry.id AND g.role='admin' AND g.revoked_at IS NULL
             AND g.expires_at IS NULL AND g.granted_at <= stamp AND u.is_active
        ) THEN RETURN false; END IF;
        previous := to_jsonb(entry);
        UPDATE public.ledger_rolegrant SET revoked_by_id=actor, revoked_at=stamp
            WHERE id=revoke_id RETURNING * INTO entry;
        operation := 'revoke';
    END IF;

    INSERT INTO public.ledger_auditevent
        (actor_id, occurred_at, action, target_type, target_id, reason, old_values, new_values)
        VALUES (actor, stamp, operation, 'role_grant', entry.id, explanation, previous, to_jsonb(entry));
    RETURN true;
END $$;
REVOKE ALL ON FUNCTION public.change_access FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.change_access TO foundation_app;
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0008_revoke_legacy_sequence_grants")]
    operations = [
        migrations.RunSQL(SQL, """
            DROP FUNCTION public.change_access;
            REVOKE UPDATE (last_login) ON accounts_user FROM foundation_app;
        """)
    ]
