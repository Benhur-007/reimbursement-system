from django.db import migrations


# These are cross-table constraints. Django CheckConstraint cannot follow joins.
APPROVAL = r"""
CREATE FUNCTION check_reviewer() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT FROM ledger_revision WHERE id = NEW.revision_id AND owner_id = NEW.reviewer_id)
    THEN RAISE EXCEPTION 'Own review' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER independent_review BEFORE INSERT ON ledger_review
    FOR EACH ROW EXECUTE FUNCTION check_reviewer();

CREATE FUNCTION check_decision() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    reviewed record;
BEGIN
    SELECT r.*, v.request_id, v.owner_id, v.number, v.requested_cents, b.term
        INTO STRICT reviewed FROM ledger_review r
        JOIN ledger_revision v ON v.id = r.revision_id
        JOIN ledger_eventbudget b ON b.id = v.event_id
        WHERE r.id = NEW.review_id;

    IF reviewed.returned OR reviewed.owner_id IN (reviewed.reviewer_id, NEW.decided_by_id)
        OR EXISTS (SELECT FROM ledger_revision
                   WHERE request_id = reviewed.request_id AND number > reviewed.number)
        OR EXISTS (SELECT FROM ledger_review
                   WHERE revision_id = reviewed.revision_id
                     AND (reviewed_at, id) > (reviewed.reviewed_at, reviewed.id))
    THEN RAISE EXCEPTION 'Ineligible review' USING ERRCODE = '23514';
    END IF;

    IF NEW.outcome = 'approve' THEN
        IF EXISTS (SELECT FROM ledger_reviewflag
                   WHERE revision_id = reviewed.revision_id AND resolved_at IS NULL)
        THEN RAISE EXCEPTION 'Unresolved warning' USING ERRCODE = '23514';
        END IF;
        IF NOT EXISTS (
            SELECT FROM ledger_approvedexpense e
            JOIN ledger_fundingsource f ON f.id = e.fund_id
            WHERE e.decision_id = NEW.id AND e.request_id = reviewed.request_id
              AND f.term = reviewed.term
              AND e.approved_cents <= reviewed.requested_cents
              AND (e.approved_cents = reviewed.requested_cents OR NEW.reason ~ '\S')
              AND (e.approved_cents <= LEAST(NEW.event_available_cents, NEW.fund_available_cents)
                   OR NEW.overrun_reason ~ '\S')
        ) THEN RAISE EXCEPTION 'Missing or invalid approved expense' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NULL;
END $$;

CREATE CONSTRAINT TRIGGER decision_integrity AFTER INSERT ON ledger_decision
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION check_decision();

-- Also block expenses added later against a rejection or return.
CREATE FUNCTION require_approval() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT FROM ledger_decision WHERE id = NEW.decision_id AND outcome = 'approve')
    THEN RAISE EXCEPTION 'Approval required' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER approved_only BEFORE INSERT ON ledger_approvedexpense
    FOR EACH ROW EXECUTE FUNCTION require_approval();
"""

SETTLEMENT = r"""
-- Stage item changes before closing or cancelling. Serialize against the group row.
CREATE FUNCTION check_payment_write() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    payment ledger_paymentgroup%ROWTYPE;
BEGIN
    SELECT * INTO STRICT payment FROM ledger_paymentgroup WHERE id = NEW.group_id FOR UPDATE;
    IF payment.status IN ('closed', 'cancelled')
    THEN RAISE EXCEPTION 'Final group is locked' USING ERRCODE = '23514';
    END IF;
    IF TG_TABLE_NAME = 'ledger_paymentevent' THEN
        IF payment.payee_id = NEW.actor_id
        THEN RAISE EXCEPTION 'Own payment' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER writable_item BEFORE INSERT OR UPDATE ON ledger_groupitem
    FOR EACH ROW EXECUTE FUNCTION check_payment_write();
CREATE TRIGGER independent_event BEFORE INSERT ON ledger_paymentevent
    FOR EACH ROW EXECUTE FUNCTION check_payment_write();

-- Check the final state after the group, events and allocations have been saved.
CREATE FUNCTION reconcile_group() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    payment ledger_paymentgroup%ROWTYPE;
    group_key bigint;
BEGIN
    IF TG_TABLE_NAME = 'ledger_paymentgroup' THEN
        group_key := NEW.id;
        IF TG_OP = 'UPDATE' AND OLD.status IN ('closed', 'cancelled')
        THEN RAISE EXCEPTION 'Final group is locked' USING ERRCODE = '23514';
        END IF;
    ELSE
        group_key := NEW.group_id;
        IF TG_OP = 'UPDATE' AND (OLD.group_id, OLD.expense_id) <> (NEW.group_id, NEW.expense_id)
        THEN RAISE EXCEPTION 'Cannot reassign an item' USING ERRCODE = '23514';
        END IF;
    END IF;

    SELECT * INTO STRICT payment FROM ledger_paymentgroup WHERE id = group_key FOR UPDATE;
    IF NOT EXISTS (SELECT FROM ledger_groupitem WHERE group_id = group_key)
    THEN RAISE EXCEPTION 'Empty payment group' USING ERRCODE = '23514';
    END IF;

    IF EXISTS (
        SELECT FROM ledger_groupitem i
        JOIN ledger_approvedexpense e ON e.id = i.expense_id
        JOIN ledger_request r ON r.id = e.request_id
        WHERE i.group_id = group_key AND (
            r.owner_id <> payment.payee_id
            OR (i.released_at IS NOT NULL) <> (payment.status = 'cancelled')
            OR (i.actual_cents IS NOT NULL) <> (payment.status = 'closed')
            OR i.actual_cents > e.approved_cents
            OR (i.actual_cents < e.approved_cents AND i.shortfall_reason !~ '\S')
        )
    ) THEN RAISE EXCEPTION 'Invalid payment item' USING ERRCODE = '23514';
    END IF;

    IF payment.status = 'closed' THEN
        IF payment.method = 'cheque' AND payment.confirmed_total_cents > 0 AND NOT EXISTS (
            SELECT FROM ledger_paymentevent WHERE group_id = group_key AND status = 'cheque_received'
        ) THEN RAISE EXCEPTION 'Cheque receipt required' USING ERRCODE = '23514';
        END IF;
        IF payment.confirmed_total_cents <> (
            SELECT sum(actual_cents) FROM ledger_groupitem WHERE group_id = group_key
        ) THEN RAISE EXCEPTION 'Payment does not reconcile' USING ERRCODE = '23514';
        END IF;
        IF NOT EXISTS (SELECT FROM ledger_paymentevent
                       WHERE group_id = group_key AND status = 'closed'
                         AND actor_id <> payment.payee_id)
        THEN RAISE EXCEPTION 'Missing external confirmation' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NULL;
END $$;

CREATE FUNCTION confirm_closure_event() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status = 'closed' AND NOT EXISTS (
        SELECT FROM ledger_paymentgroup WHERE id = NEW.group_id AND status = 'closed'
    ) THEN RAISE EXCEPTION 'Closure event without closure' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER closure_event AFTER INSERT ON ledger_paymentevent
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION confirm_closure_event();

CREATE CONSTRAINT TRIGGER reconcile_payment AFTER INSERT OR UPDATE ON ledger_paymentgroup
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION reconcile_group();
CREATE CONSTRAINT TRIGGER reconcile_item AFTER INSERT OR UPDATE ON ledger_groupitem
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION reconcile_group();
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0004_financial_records")]
    operations = [
        migrations.RunSQL(
            APPROVAL + SETTLEMENT,
            """
            DROP TRIGGER closure_event ON ledger_paymentevent;
            DROP FUNCTION confirm_closure_event();
            DROP TRIGGER writable_item ON ledger_groupitem;
            DROP TRIGGER independent_event ON ledger_paymentevent;
            DROP FUNCTION check_payment_write();
            DROP TRIGGER independent_review ON ledger_review;
            DROP FUNCTION check_reviewer();
            DROP TRIGGER reconcile_item ON ledger_groupitem;
            DROP TRIGGER reconcile_payment ON ledger_paymentgroup;
            DROP FUNCTION reconcile_group();
            DROP TRIGGER approved_only ON ledger_approvedexpense;
            DROP FUNCTION require_approval();
            DROP TRIGGER decision_integrity ON ledger_decision;
            DROP FUNCTION check_decision();
            """,
        ),
    ]
