from django.db import migrations

SQL = r"""
CREATE FUNCTION record_payment(actor bigint, target bigint, expected bigint, op text, data jsonb)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE
    g ledger_paymentgroup%ROWTYPE;
    ids bigint[];
    member_id bigint;
    last_event bigint;
    prior text;
    next_state text;
    received boolean;
    stamp timestamptz;
    proof text := coalesce(data->>'evidence','');
    explanation text := coalesce(data->>'reason','');
    ref text := data->>'reference';
    total bigint := (data->>'total')::bigint;
    part record;
    allocated numeric := 0;
    amount bigint;
    why text;
BEGIN
    PERFORM FROM accounts_user WHERE id=actor AND is_active FOR SHARE;
    IF NOT FOUND OR op IS NULL THEN RETURN -1; END IF;
    IF op='draft' AND target IS NULL THEN
        ids := ARRAY(SELECT jsonb_object_keys(data->'expenses')::bigint);
        IF cardinality(ids)=0 THEN RETURN -2; END IF;
        SELECT r.owner_id INTO member_id FROM ledger_approvedexpense e
          JOIN ledger_request r ON r.id=e.request_id WHERE e.id=ids[1];
    ELSE
        SELECT * INTO g FROM ledger_paymentgroup WHERE id=target FOR UPDATE;
        IF NOT FOUND OR g.status IN ('closed','cancelled') THEN RETURN -2; END IF;
        SELECT max(id),bool_or(status='cheque_received') INTO last_event,received
            FROM ledger_paymentevent WHERE group_id=target;
        IF last_event IS DISTINCT FROM expected OR last_event IS NULL THEN RETURN -2; END IF;
        ids := ARRAY(SELECT expense_id FROM ledger_groupitem WHERE group_id=target);
        member_id := g.payee_id;
        prior := g.status;
    END IF;
    IF member_id IS NULL OR member_id=actor THEN RETURN -1; END IF;

    -- Same event-before-source order as approvals. Lock each set by ID.
    IF op='close' THEN
        PERFORM FROM ledger_eventbudget WHERE id IN
            (SELECT event_id FROM finance_usage WHERE id=ANY(ids)) ORDER BY id FOR UPDATE;
        PERFORM FROM ledger_fundingsource WHERE id IN
            (SELECT fund_id FROM finance_usage WHERE id=ANY(ids)) ORDER BY id FOR UPDATE;
    END IF;
    PERFORM FROM ledger_approvedexpense WHERE id=ANY(ids) ORDER BY id FOR UPDATE;
    IF NOT finance_authority(actor,false) THEN RETURN -1; END IF;
    IF cardinality(ids)<>(SELECT count(*) FROM ledger_approvedexpense e
        JOIN ledger_request r ON r.id=e.request_id
        WHERE e.id=ANY(ids) AND r.owner_id=member_id AND r.status='approved')
    THEN RETURN -2; END IF;
    stamp := clock_timestamp();

    IF op='draft' AND target IS NULL THEN
        IF EXISTS (SELECT FROM ledger_groupitem WHERE expense_id=ANY(ids) AND released_at IS NULL)
          OR EXISTS (SELECT FROM unnest(ids) k WHERE (data->'expenses'->>k::text)::bigint
            IS DISTINCT FROM coalesce((SELECT max(id) FROM ledger_groupitem WHERE expense_id=k),0))
        THEN RETURN -2; END IF;
        IF (SELECT sum(approved_cents) FROM ledger_approvedexpense WHERE id=ANY(ids))
            > 9223372036854775807 THEN RETURN -3; END IF;
        next_state := 'draft';
        INSERT INTO ledger_paymentgroup(payee_id,method,other_method,status,created_at,external_reference)
            VALUES(member_id,data->>'method',coalesce(data->>'other',''),next_state,stamp,'')
            RETURNING id INTO target;
        INSERT INTO ledger_groupitem(group_id,expense_id,shortfall_reason)
            SELECT target,id,'' FROM ledger_approvedexpense WHERE id=ANY(ids);
    ELSIF op='submit' AND prior='draft' AND ref ~ '^\S+$' AND proof ~ '\S' THEN
        PERFORM pg_advisory_xact_lock(363,hashtext(g.method||lower(ref)));
        IF EXISTS (SELECT FROM ledger_paymentgroup WHERE method=g.method
            AND lower(external_reference)=lower(ref)) THEN RETURN -5; END IF;
        next_state := 'submitted';
        UPDATE ledger_paymentgroup SET
            requisition_number=CASE WHEN method='cheque' THEN ref END,
            external_reference=ref WHERE id=target;
    ELSIF op='hold' AND prior IN ('submitted','cheque_received') AND explanation ~ '\S'
            AND (total IS NULL OR total>=0) THEN
        next_state := 'on_hold';
    ELSIF op='resume' AND prior='on_hold' AND proof ~ '\S' THEN
        next_state := CASE WHEN received THEN 'cheque_received' ELSE 'submitted' END;
    ELSIF op='receive' AND prior IN ('submitted','on_hold') AND g.method='cheque'
            AND NOT received AND proof ~ '\S' THEN
        next_state := 'cheque_received';
    ELSIF op='cancel' AND explanation ~ '\S' AND (prior='draft' OR
          (prior='on_hold' AND proof ~ '\S' AND data->>'stopped'='true')) THEN
        next_state := 'cancelled';
        UPDATE ledger_groupitem SET released_at=stamp WHERE group_id=target;
    ELSIF op='close' AND proof ~ '\S' AND data->>'confirmed'='true' AND
        ((total=0 AND prior='on_hold' AND explanation ~ '\S') OR
         (total>0 AND ((prior='submitted' AND g.method<>'cheque') OR
                       (prior='cheque_received' AND g.method='cheque' AND received)))) THEN
        next_state := 'closed';
        IF (SELECT count(*) FROM jsonb_object_keys(data->'items'))<>cardinality(ids)
        THEN RETURN -4; END IF;
        FOR part IN SELECT id,approved_cents FROM ledger_approvedexpense WHERE id=ANY(ids) LOOP
            amount := (data->'items'->part.id::text->>'amount')::bigint;
            why := coalesce(data->'items'->part.id::text->>'reason','');
            IF amount IS NULL OR amount NOT BETWEEN 0 AND part.approved_cents
                OR (amount<part.approved_cents AND why !~ '\S') THEN RETURN -4; END IF;
            allocated := allocated+amount;
        END LOOP;
        IF allocated<>total THEN RETURN -4; END IF;
        UPDATE ledger_groupitem SET
            actual_cents=(data->'items'->expense_id::text->>'amount')::bigint,
            shortfall_reason=coalesce(data->'items'->expense_id::text->>'reason','')
            WHERE group_id=target;
    ELSE RETURN -2;
    END IF;
    INSERT INTO ledger_paymentevent(group_id,actor_id,occurred_at,status,evidence_reference,reason)
        VALUES(target,actor,stamp,next_state,proof,explanation) RETURNING id INTO last_event;
    UPDATE ledger_paymentgroup SET status=next_state,
        confirmed_total_cents=CASE WHEN next_state='closed' THEN total END,
        completed_at=CASE WHEN next_state='closed' THEN stamp END WHERE id=target;
    INSERT INTO ledger_auditevent(actor_id,occurred_at,action,request_id,target_type,target_id,
                                  reason,old_values,new_values)
        SELECT actor,stamp,'status',request_id,'payment_event',last_event,explanation,
            jsonb_build_object('status',prior),
            jsonb_build_object('group',target,'status',next_state,'operation',op,'group_cents',total)
        FROM ledger_approvedexpense WHERE id=ANY(ids);
    -- Run the deferred row-lock checks with routine rights, never grant table UPDATE.
    SET CONSTRAINTS reconcile_payment, reconcile_item, closure_event IMMEDIATE;
    SET CONSTRAINTS reconcile_payment, reconcile_item, closure_event DEFERRED;
    RETURN target;
END $$;
REVOKE ALL ON FUNCTION record_payment FROM PUBLIC;
GRANT EXECUTE ON FUNCTION record_payment TO foundation_app;
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0014_balance_guard")]
    operations = [migrations.RunSQL(SQL, "DROP FUNCTION record_payment")]
