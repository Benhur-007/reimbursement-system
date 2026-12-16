"""Upgrade the installed routine without changing existing payment history."""

from importlib import import_module

from django.db import migrations

# Use the frozen definition, never a runtime database's function source.
PREVIOUS = import_module("ledger.migrations.0015_payments").SQL.replace(
    "CREATE FUNCTION record_payment", "CREATE OR REPLACE FUNCTION record_payment"
)


def replace_once(sql, old, new):
    if sql.count(old) != 1:
        raise ValueError("Unexpected 0015 payment routine")
    return sql.replace(old, new)


# Wait for the reference before taking the grant lock, so revocations can
# complete while the reference is busy. Capture the event time only afterward.
LOCK = "        PERFORM pg_advisory_xact_lock(363,hashtext(g.method||lower(ref)));"
AUTH = "    IF NOT finance_authority(actor,false) THEN RETURN -1; END IF;"
UPDATED = replace_once(PREVIOUS, LOCK + "\n", "")
UPDATED = replace_once(
    UPDATED,
    AUTH,
    r"""    IF op='submit' AND prior='draft' AND ref ~ '^\S+$' AND proof ~ '\S' THEN
"""
    + LOCK
    + """
    END IF;
"""
    + AUTH,
)
UPDATED = replace_once(
    UPDATED,
    r"OR (amount<part.approved_cents AND why !~ '\S')",
    r"OR ((amount<part.approved_cents) <> (why ~ '\S'))",
)

# Also protect writes outside the web routine. Preserve historical records.
GUARD = r"""
CREATE FUNCTION check_full_payment_reason() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
    IF NEW.actual_cents IS NOT NULL AND NEW.shortfall_reason <> ''
        AND NEW.actual_cents=(SELECT approved_cents FROM ledger_approvedexpense
                              WHERE id=NEW.expense_id) THEN
        IF NEW.shortfall_reason ~ '\S' THEN
            RAISE EXCEPTION 'Full reimbursement cannot have a shortfall reason'
                USING ERRCODE='23514';
        END IF;
        NEW.shortfall_reason := '';
    END IF;
    RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION check_full_payment_reason FROM PUBLIC;
CREATE TRIGGER full_payment_reason BEFORE INSERT OR UPDATE OF actual_cents,shortfall_reason
ON ledger_groupitem FOR EACH ROW EXECUTE FUNCTION check_full_payment_reason();
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0015_payments")]
    operations = [
        migrations.RunSQL(
            UPDATED + GUARD,
            """
            DROP TRIGGER full_payment_reason ON ledger_groupitem;
            DROP FUNCTION check_full_payment_reason;
            """
            + PREVIOUS,
        )
    ]
