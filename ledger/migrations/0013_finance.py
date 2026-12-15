from django.db import migrations

READS = """
-- Count a purchase once, including when assigned to an open payment group.
CREATE VIEW finance_usage AS
SELECT e.id, v.event_id, e.fund_id, e.approved_cents,
       CASE WHEN g.status='closed' THEN i.actual_cents END AS paid
FROM ledger_approvedexpense e
JOIN ledger_decision d ON d.id=e.decision_id
JOIN ledger_review r ON r.id=d.review_id
JOIN ledger_revision v ON v.id=r.revision_id
LEFT JOIN ledger_groupitem i ON i.expense_id=e.id AND i.released_at IS NULL
LEFT JOIN ledger_paymentgroup g ON g.id=i.group_id;

CREATE VIEW finance_balances AS
WITH limits AS (
    SELECT 'event' AS kind,id,limit_cents AS allocation FROM ledger_eventbudget
    UNION ALL SELECT 'fund',id,opening_cents FROM ledger_fundingsource
), amounts AS (
    SELECT 'event' AS kind,event_id AS id,approved_cents,paid FROM finance_usage
    UNION ALL SELECT 'fund',fund_id,approved_cents,paid FROM finance_usage
)
SELECT kind,id,allocation,
    coalesce(sum(approved_cents) FILTER (WHERE paid IS NULL),0) AS reserved,
    coalesce(sum(paid),0) AS spent,
    allocation-coalesce(sum(coalesce(paid,approved_cents)),0) AS available
FROM limits LEFT JOIN amounts USING(kind,id) GROUP BY kind,id,allocation;

GRANT SELECT ON finance_balances, finance_usage TO foundation_app;

CREATE FUNCTION finance_warnings(rev bigint, total bigint, subtotal bigint, tax bigint)
RETURNS text[] LANGUAGE sql STABLE SET search_path=pg_catalog,public,pg_temp AS $$
 SELECT array_remove(ARRAY[
    CASE WHEN v.requested_cents<>total THEN 'Receipt and request differ' END,
    CASE WHEN subtotal::numeric+tax<>total THEN 'Subtotal plus tax differs from total' END,
    CASE WHEN EXISTS (
        SELECT FROM ledger_revision x WHERE x.request_id<>v.request_id
        AND x.event_id=v.event_id AND x.requested_cents=v.requested_cents
        AND x.owner_id=v.owner_id
    ) THEN 'Similar purchase for this event' END,
    CASE WHEN EXISTS (
        SELECT FROM ledger_receiptimage i JOIN ledger_receiptfile a ON a.id=i.file_id
        JOIN ledger_receiptfile b ON a.digest=b.digest AND b.request_id<>v.request_id
        WHERE i.revision_id=v.id AND a.digest<>''
    ) THEN 'Image matches another purchase' END
 ],NULL) FROM ledger_revision v WHERE v.id=rev
$$;
REVOKE ALL ON FUNCTION finance_warnings FROM PUBLIC;
GRANT EXECUTE ON FUNCTION finance_warnings TO foundation_app;
"""

AUTHORITY = """
-- Lock the grant against revocation and check expiry after acquiring business locks.
CREATE FUNCTION finance_authority(actor bigint, vp_only boolean)
RETURNS boolean LANGUAGE plpgsql SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE expires timestamptz;
BEGIN
    SELECT expires_at INTO expires FROM ledger_rolegrant
    WHERE account_id=actor AND revoked_at IS NULL AND granted_at<=clock_timestamp()
        AND (expires_at IS NULL OR expires_at>clock_timestamp())
        AND (role='vp' OR (NOT vp_only AND role='finance'))
    ORDER BY expires_at DESC, id LIMIT 1 FOR SHARE;
    RETURN FOUND AND (expires IS NULL OR expires>clock_timestamp());
END $$;
REVOKE ALL ON FUNCTION finance_authority FROM PUBLIC;
"""

ACTION = r"""
CREATE FUNCTION finance_action(actor bigint, purchase bigint, rev bigint, expected bigint,
                              op text, data jsonb)
RETURNS text LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE
    v ledger_revision%ROWTYPE;
    r ledger_review%ROWTYPE;
    b ledger_eventbudget%ROWTYPE;
    prior text;
    next_status text;
    target bigint;
    entity text;
    stamp timestamptz;
    fund bigint := (data->>'fund')::bigint;
    amount bigint := (data->>'amount')::bigint;
    event_left bigint;
    fund_left bigint;
    message text := coalesce(data->>'reason','');
    justification text := coalesce(data->>'overrun','');
    explanation text := coalesce(data->>'resolution','');
    warnings text[];
BEGIN
    PERFORM FROM accounts_user WHERE id=actor AND is_active FOR SHARE;
    IF NOT FOUND THEN RETURN 'denied'; END IF;
    SELECT * INTO v FROM ledger_revision WHERE id=rev AND request_id=purchase;
    IF NOT FOUND OR v.owner_id=actor THEN RETURN 'denied'; END IF;

    -- Same order as submission (account, event, request). Every approval
    -- also takes the chosen fund before the request, even across events.
    IF op='approve' THEN
        SELECT * INTO b FROM ledger_eventbudget WHERE id=v.event_id AND active FOR UPDATE;
        IF NOT FOUND THEN RETURN 'inactive'; END IF;
        PERFORM FROM ledger_fundingsource WHERE id=fund AND active AND term=b.term FOR UPDATE;
        IF NOT FOUND THEN RETURN 'inactive'; END IF;
    END IF;
    SELECT status INTO prior FROM ledger_request WHERE id=purchase AND owner_id=v.owner_id FOR UPDATE;
    IF NOT FOUND OR EXISTS (SELECT FROM ledger_revision WHERE request_id=purchase AND number>v.number)
        OR EXISTS (SELECT FROM ledger_approvedexpense WHERE request_id=purchase)
    THEN RETURN 'stale'; END IF;
    SELECT * INTO r FROM ledger_review WHERE revision_id=rev ORDER BY reviewed_at DESC,id DESC LIMIT 1;
    IF r.id IS DISTINCT FROM expected THEN RETURN 'stale'; END IF;

    IF op='forward' THEN
        PERFORM FROM ledger_category WHERE id=(data->>'category')::bigint AND active FOR SHARE;
        IF NOT FOUND THEN RETURN 'inactive'; END IF;
    END IF;
    IF NOT finance_authority(actor,op NOT IN ('forward','return') OR prior='ready_for_vp')
    THEN RETURN 'denied'; END IF;
    stamp := clock_timestamp();
    IF op IN ('return','reopen','reject') AND message !~ '\S' THEN RETURN 'reason'; END IF;

    IF (prior IN ('submitted','in_review') AND op IN ('forward','return') AND r.id IS NULL)
        OR (prior='rejected' AND op='reopen' AND EXISTS (
            SELECT FROM ledger_decision WHERE review_id=r.id AND outcome='reject'))
    THEN
        entity := 'review';
        next_status := 'needs_correction';
        IF op='forward' THEN
            IF (data->>'checked') IS DISTINCT FROM 'true'
                OR (data->>'subtotal') IS NULL OR (data->>'tax') IS NULL
                OR v.image_count<>(SELECT count(*) FROM ledger_receiptimage WHERE revision_id=rev)
            THEN RETURN 'incomplete'; END IF;
            warnings := finance_warnings(rev,(data->>'total')::bigint,
                                        (data->>'subtotal')::bigint,(data->>'tax')::bigint);
            IF cardinality(warnings)>0 AND (explanation !~ '\S'
                OR to_jsonb(warnings) IS DISTINCT FROM data->'warnings')
            THEN RETURN 'warnings'; END IF;
            INSERT INTO ledger_reviewflag
                (revision_id,kind,source,resolved_by_id,resolved_at,resolution)
                SELECT rev,kind,'rule',actor,stamp,explanation FROM unnest(warnings) kind;
            next_status := 'ready_for_vp';
        END IF;
        INSERT INTO ledger_review(revision_id,reviewer_id,reviewed_at,category_id,merchant,
            purchased_on,verified_cents,subtotal_cents,tax_cents,private_note,member_message,returned)
        VALUES(rev,actor,stamp,(data->>'category')::bigint,coalesce(data->>'merchant',''),
            (data->>'date')::date,(data->>'total')::bigint,(data->>'subtotal')::bigint,
            (data->>'tax')::bigint,coalesce(data->>'note',''),message,op<>'forward')
        RETURNING id INTO target;
    ELSIF prior='ready_for_vp' AND op IN ('approve','reject','return') AND NOT r.returned
          AND NOT EXISTS (SELECT FROM ledger_decision WHERE review_id=r.id)
    THEN
        entity := 'decision';
        next_status := CASE op WHEN 'approve' THEN 'approved'
                               WHEN 'reject' THEN 'rejected' ELSE 'needs_correction' END;
        IF op='approve' THEN
            IF amount IS NULL OR amount NOT BETWEEN 1 AND v.requested_cents THEN RETURN 'amount'; END IF;
            IF amount<v.requested_cents AND message !~ '\S' THEN RETURN 'reason'; END IF;
            IF r.subtotal_cents IS NULL OR r.tax_cents IS NULL THEN RETURN 'incomplete'; END IF;
            -- A new matching submission can appear after verification.
            warnings := finance_warnings(rev,r.verified_cents,r.subtotal_cents,r.tax_cents);
            IF EXISTS (SELECT FROM ledger_reviewflag WHERE revision_id=rev AND resolved_at IS NULL)
            THEN RETURN 'warnings'; END IF;
            warnings := ARRAY(SELECT w FROM unnest(warnings) w WHERE NOT EXISTS (
                SELECT FROM ledger_reviewflag WHERE revision_id=rev AND kind=w));
            IF cardinality(warnings)>0 AND (explanation !~ '\S'
                OR to_jsonb(warnings) IS DISTINCT FROM data->'warnings')
            THEN RETURN 'warnings'; END IF;
            SELECT available INTO STRICT event_left FROM finance_balances WHERE kind='event' AND id=b.id;
            SELECT available INTO STRICT fund_left FROM finance_balances WHERE kind='fund' AND id=fund;
            IF event_left IS DISTINCT FROM (data->>'event_left')::bigint
                OR fund_left IS DISTINCT FROM (data->>'fund_left')::bigint
            THEN RETURN 'balance'; END IF;
            IF amount>least(event_left,fund_left) AND justification !~ '\S' THEN RETURN 'overrun'; END IF;
            INSERT INTO ledger_reviewflag
                (revision_id,kind,source,resolved_by_id,resolved_at,resolution)
                SELECT rev,kind,'rule',actor,stamp,explanation FROM unnest(warnings) kind;
        END IF;
        INSERT INTO ledger_decision(review_id,decided_by_id,decided_at,outcome,reason,
            event_available_cents,fund_available_cents,overrun_reason)
        VALUES(r.id,actor,stamp,op,message,event_left,fund_left,justification) RETURNING id INTO target;
        IF op='approve' THEN
            INSERT INTO ledger_approvedexpense(request_id,decision_id,fund_id,approved_cents,approved_at)
            VALUES(purchase,target,fund,amount,stamp);
        END IF;
    ELSE RETURN 'stale';
    END IF;

    UPDATE ledger_request SET status=next_status WHERE id=purchase;
    INSERT INTO ledger_auditevent(actor_id,occurred_at,action,request_id,target_type,target_id,
                                  reason,old_values,new_values)
    VALUES(actor,stamp,'status',purchase,entity,target,message,
        jsonb_build_object('status',prior,'revision',rev,'review',expected),
        jsonb_build_object('status',next_status,'operation',op,'revision',rev,
                           'approved_cents',amount,'fund',fund));
    RETURN 'ok';
END $$;
REVOKE ALL ON FUNCTION finance_action FROM PUBLIC;
GRANT EXECUTE ON FUNCTION finance_action TO foundation_app;
"""

CATALOG = """
CREATE FUNCTION finance_catalog(actor bigint, kind text, item bigint, expected jsonb, data jsonb)
RETURNS text LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE
    old_row jsonb;
    new_row jsonb;
    label text := data->>'name';
    period text := data->>'term';
    cents bigint := (data->>'amount')::bigint;
    enabled boolean := (data->>'active')::boolean;
    fund bigint := (data->>'fund')::bigint;
BEGIN
    PERFORM FROM accounts_user WHERE id=actor AND is_active FOR SHARE;
    IF NOT FOUND THEN RETURN 'denied'; END IF;
    CASE kind
        WHEN 'event' THEN
            SELECT to_jsonb(t) INTO old_row FROM ledger_eventbudget t WHERE id=item FOR UPDATE;
            IF enabled THEN
                PERFORM FROM ledger_fundingsource WHERE id=fund AND active AND term=period FOR SHARE;
                IF NOT FOUND THEN RETURN 'inactive'; END IF;
            END IF;
        WHEN 'fund' THEN
            SELECT to_jsonb(t) INTO old_row FROM ledger_fundingsource t WHERE id=item FOR UPDATE;
            IF NOT enabled AND EXISTS (
                SELECT FROM ledger_eventbudget WHERE default_fund_id=item AND active
            ) THEN RETURN 'in_use'; END IF;
        WHEN 'category' THEN
            SELECT to_jsonb(t) INTO old_row FROM ledger_category t WHERE id=item FOR UPDATE;
        ELSE RETURN 'denied';
    END CASE;
    IF NOT finance_authority(actor,true) THEN RETURN 'denied'; END IF;
    IF old_row IS DISTINCT FROM expected OR (item IS NOT NULL AND
        (old_row IS NULL OR old_row->>'name' IS DISTINCT FROM label OR
         old_row->>'term' IS DISTINCT FROM period))
    THEN RETURN 'stale'; END IF;
    IF item IS NULL THEN
        CASE kind
            WHEN 'event' THEN
                INSERT INTO ledger_eventbudget AS t(name,term,limit_cents,default_fund_id,active)
                VALUES(label,period,cents,fund,enabled) RETURNING to_jsonb(t) INTO new_row;
            WHEN 'fund' THEN
                INSERT INTO ledger_fundingsource AS t(name,term,opening_cents,active)
                VALUES(label,period,cents,enabled) RETURNING to_jsonb(t) INTO new_row;
            WHEN 'category' THEN
                INSERT INTO ledger_category AS t(name,active)
                VALUES(label,enabled) RETURNING to_jsonb(t) INTO new_row;
        END CASE;
    ELSE
        CASE kind
            WHEN 'event' THEN
                UPDATE ledger_eventbudget t SET limit_cents=cents,default_fund_id=fund,active=enabled
                WHERE id=item RETURNING to_jsonb(t) INTO new_row;
            WHEN 'fund' THEN
                UPDATE ledger_fundingsource t SET opening_cents=cents,active=enabled
                WHERE id=item RETURNING to_jsonb(t) INTO new_row;
            WHEN 'category' THEN
                UPDATE ledger_category t SET active=enabled
                WHERE id=item RETURNING to_jsonb(t) INTO new_row;
        END CASE;
    END IF;
    INSERT INTO ledger_auditevent(actor_id,occurred_at,action,target_type,target_id,reason,
                                  old_values,new_values)
    VALUES(actor,clock_timestamp(),'catalog',kind,(new_row->>'id')::bigint,
           coalesce(data->>'reason',''),coalesce(old_row,'{}'),new_row);
    RETURN 'ok';
END $$;
REVOKE ALL ON FUNCTION finance_catalog FROM PUBLIC;
GRANT EXECUTE ON FUNCTION finance_catalog TO foundation_app;
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0012_member_submission")]
    operations = [
        migrations.RunSQL(
            READS + AUTHORITY + ACTION + CATALOG,
            """
            DROP FUNCTION finance_catalog, finance_action, finance_authority, finance_warnings;
            DROP VIEW finance_balances, finance_usage;
            """,
        )
    ]
