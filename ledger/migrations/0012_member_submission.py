from django.db import migrations

SIGNATURE = "public.submit_purchase(bigint,uuid,bigint,bigint,bigint,text,text,bigint,bigint[])"

# Existing evidence triggers resolve relations in the owner-controlled public schema.
SQL = """
CREATE FUNCTION public.submit_purchase(
    actor bigint, retry uuid, purchase bigint, expected bigint, budget bigint,
    description text, email text, cents bigint, files bigint[]
) RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE
    eligible integer;
    prior ledger_revision%ROWTYPE;
    saved ledger_revision%ROWTYPE;
    before_values jsonb := '{}';
    operation text := 'submit';
    stamp timestamptz;
BEGIN
    -- Serialize the owner's keys and stage consumption, including first submissions.
    PERFORM FROM accounts_user WHERE id=actor AND is_active FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT * INTO saved FROM ledger_revision WHERE owner_id=actor AND submission_key=retry;
    IF FOUND THEN
        IF (saved.number=1 AND purchase IS NULL AND expected IS NULL OR
            saved.request_id=purchase AND EXISTS (
                SELECT FROM ledger_revision WHERE id=expected AND request_id=purchase
                  AND number=saved.number-1))
            AND (saved.event_id,saved.purpose,saved.contact,saved.requested_cents)
                = (budget,description,email,cents)
            AND files=ARRAY(SELECT file_id FROM ledger_receiptimage
                            WHERE revision_id=saved.id ORDER BY position)
        THEN RETURN saved.request_id; END IF;
        RETURN NULL;
    END IF;

    PERFORM FROM ledger_eventbudget WHERE id=budget AND active FOR SHARE;
    IF NOT FOUND OR files IS NULL OR cardinality(files) NOT BETWEEN 1 AND 5
        OR array_ndims(files) <> 1 OR cents <= 0 THEN RETURN NULL; END IF;

    IF purchase IS NOT NULL THEN
        PERFORM FROM ledger_request WHERE id=purchase AND owner_id=actor
            AND status='needs_correction' FOR UPDATE;
        IF NOT FOUND THEN RETURN NULL; END IF;
        SELECT * INTO prior FROM ledger_revision WHERE request_id=purchase
            ORDER BY number DESC LIMIT 1;
        IF NOT FOUND OR prior.id IS DISTINCT FROM expected OR EXISTS (
            SELECT FROM ledger_approvedexpense WHERE request_id=purchase
        ) OR NOT coalesce((
            SELECT r.returned OR d.outcome='return' FROM ledger_review r
            LEFT JOIN ledger_decision d ON d.review_id=r.id
            WHERE r.revision_id=prior.id ORDER BY r.reviewed_at DESC,r.id DESC LIMIT 1
        ), false) THEN RETURN NULL; END IF;
        before_values := jsonb_build_object('status','needs_correction','revision',prior.number,
            'requested_cents',prior.requested_cents,'image_count',prior.image_count);
        operation := 'correct';
    ELSIF expected IS NOT NULL THEN RETURN NULL;
    END IF;

    -- Count distinct rows so repeating an ID cannot satisfy the check.
    PERFORM FROM ledger_receiptfile f WHERE f.id=ANY(files) AND (
        (f.staged_by_id=actor AND f.request_id IS NULL) OR
        (f.request_id=purchase AND EXISTS (
            SELECT FROM ledger_receiptimage WHERE file_id=f.id AND revision_id=prior.id
        ))) ORDER BY f.id FOR UPDATE;
    GET DIAGNOSTICS eligible = ROW_COUNT;
    IF eligible <> cardinality(files) THEN RETURN NULL; END IF;

    stamp := clock_timestamp();
    IF purchase IS NULL THEN
        INSERT INTO ledger_request (owner_id,status) VALUES (actor,'submitted')
            RETURNING id INTO purchase;
    ELSE
        UPDATE ledger_request SET status='submitted' WHERE id=purchase;
    END IF;
    INSERT INTO ledger_revision (request_id,owner_id,submission_key,number,event_id,
        purpose,contact,requested_cents,submitted_at,image_count)
    VALUES (purchase,actor,retry,coalesce(prior.number,0)+1,budget,
        description,email,cents,stamp,cardinality(files)) RETURNING * INTO saved;

    UPDATE ledger_receiptfile SET request_id=purchase, staged_by_id=NULL
        WHERE id=ANY(files) AND staged_by_id=actor AND request_id IS NULL;
    INSERT INTO ledger_receiptimage (revision_id,file_id,position)
        SELECT saved.id, file, ordinal FROM unnest(files) WITH ORDINALITY AS t(file,ordinal);
    INSERT INTO ledger_auditevent (actor_id,occurred_at,action,request_id,target_type,
        target_id,reason,old_values,new_values)
    VALUES (actor,stamp,operation,purchase,'revision',saved.id,'',before_values,
        jsonb_build_object('status','submitted','revision',saved.number,
            'requested_cents',cents,'image_count',saved.image_count));
    RETURN purchase;
END $$;
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0011_password_upgrade")]
    operations = [
        migrations.RunSQL(
            SQL + f"REVOKE ALL ON FUNCTION {SIGNATURE} FROM PUBLIC; "
            f"GRANT EXECUTE ON FUNCTION {SIGNATURE} TO foundation_app;",
            f"DROP FUNCTION {SIGNATURE}",
        )
    ]
