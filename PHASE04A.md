# Phase 04A · Member purchases

Start from verified main `f6a9b1b`. The BUS 362 report, slide walkthrough, connected Figma member flow and instructor feedback inform the layout. The approved 0A rules govern the fields, references and correction history. Keep internal records authoritative. Requisitions, budgets and funds stay outside member writes.

## Design before implementation

No new dependency or service. Use the existing private receipt library and local PostgreSQL. Add one restricted function in ledger 0012 for member submissions. Keep direct grants unchanged. Django verifies private bytes, limits and a signed owner, action, revision and retry key. PostgreSQL serializes concurrent submissions and rechecks ownership and state before binding stages, saving the revision and recording the audit together. Preserve existing images and reviews. Use fictional events for practice and test-only records for returns. No Finance operations.

Expect enlarged text and financial rows to fit, one reference per successful form, no partial writes on error, one winner on competing corrections and no cross-member reads or edits. Verify both scripts and inspect desktop and phone captures before independent review.

## Practice catalog

An empty installation has no events. Add an optional offline `demo_events` command using the existing operator connection after first-admin setup. Insert only two fixed fictional choices and their common fictional fund, with audit records. Never update existing rows. This requires no new web privileges and cannot return purchases or change spending.
