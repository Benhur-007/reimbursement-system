# Finance review and approval

Branch codex/phase-04b starts at merged main 31b6cc4. Commit 2ad1b07 closes 04A and normalizes search whitespace.

## Database checkpoint

Migration 0013 adds two restricted write routines. Manual review and VP decision are separate transitions even for the same VP. Use a current review ID and compare displayed balances after locking the event and selected source. A rejection can be reopened by appending a return, preserving the original decision. No payment grants change.

Resume with scripts/postgres start, .venv/bin/python manage.py migrate and .venv/bin/python manage.py test ledger.test_workflow. Complete the screens, browser checks and documentation before submitting for independent QA.
