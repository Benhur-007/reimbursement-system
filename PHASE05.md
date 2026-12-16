# Phase 05 · Assisted verification

## Proposed changes

Add one append-only PostgreSQL table for attempt metadata. Give the web role insert and read access only. Record actor, revision, ordered image IDs, provider, model, elapsed milliseconds, outcome and usage in images. Keep extracted text and drafts out of the database and logs. Existing human verification remains the only way to save reviewed fields.

Candidate local provider uses macOS Vision through a Swift command-line helper compiled with the installed developer tools into ignored .local/. No new Python packages, external account, network service, secrets or background jobs. Manual operation requires none of these tools.

## Exercise

Use a fictional $41.60 receipt and request $40.00. In another account with Finance access, open the request and choose Read receipts. Compare the [example](docs/phase-05/desktop.png) with the original, fill empty fields and correct any errors. Confirm only after checking every image. Explain the difference when prompted. Check that the Internal Log remains unchanged before a VP decision. Repeat manually with assistance disabled.

Reproduce the simulated discrepancy and timeout with `MEMBER_SCREENSHOTS=1 .venv/bin/python manage.py test ledger.test_finance_browser`. Captures go to ignored .local/04a/ alongside the other Finance journeys.
