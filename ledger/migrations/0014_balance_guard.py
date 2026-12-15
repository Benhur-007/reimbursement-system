from django.db import migrations

# Aggregate with PostgreSQL numeric before comparing with signed snapshot bounds.
SQL = """
CREATE FUNCTION guard_available() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog, public, pg_temp AS $$
DECLARE budget bigint; source_id bigint;
BEGIN
    IF TG_TABLE_NAME='ledger_approvedexpense' THEN
        SELECT event_id INTO STRICT budget FROM finance_usage WHERE id=NEW.id;
        source_id := NEW.fund_id;
    ELSIF TG_TABLE_NAME='ledger_eventbudget' THEN
        budget := NEW.id;
    ELSE
        source_id := NEW.id;
    END IF;
    IF EXISTS (SELECT FROM finance_balances WHERE
        ((kind='event' AND id=budget) OR (kind='fund' AND id=source_id))
        AND available < -9223372036854775808::numeric)
    THEN RAISE EXCEPTION 'Balance outside snapshot range' USING ERRCODE='22003';
    END IF;
    RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION guard_available FROM PUBLIC;
CREATE TRIGGER approval_range AFTER INSERT ON ledger_approvedexpense
    FOR EACH ROW EXECUTE FUNCTION guard_available();
CREATE TRIGGER budget_range AFTER UPDATE OF limit_cents ON ledger_eventbudget
    FOR EACH ROW EXECUTE FUNCTION guard_available();
CREATE TRIGGER source_range AFTER UPDATE OF opening_cents ON ledger_fundingsource
    FOR EACH ROW EXECUTE FUNCTION guard_available();
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0013_finance")]
    operations = [
        migrations.RunSQL(SQL, """
        DROP TRIGGER approval_range ON ledger_approvedexpense;
        DROP TRIGGER budget_range ON ledger_eventbudget;
        DROP TRIGGER source_range ON ledger_fundingsource;
        DROP FUNCTION guard_available;
        """)
    ]
