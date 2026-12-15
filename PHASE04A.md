# Phase 04A · Member purchases

Start from verified main `f6a9b1b`. The BUS 362 report, slide walkthrough, connected Figma member flow and instructor feedback inform the layout. The approved 0A rules govern the fields, references and correction history. Keep internal records authoritative. Requisitions, budgets and funds stay outside member writes.

## Design before implementation

No new dependency or service. Use the existing private receipt library and local PostgreSQL. Add one restricted function in ledger 0012 for member submissions. Keep direct grants unchanged. Django verifies private bytes, limits and a signed owner, action, revision and retry key. PostgreSQL serializes concurrent submissions and rechecks ownership and state before binding stages, saving the revision and recording the audit together. Preserve existing images and reviews. Use fictional events for practice and test-only records for returns. No Finance operations.

Expect enlarged text and financial rows to fit, one reference per successful form, no partial writes on error, one winner on competing corrections and no cross-member reads or edits. Verify both scripts and inspect desktop and phone captures before independent review.

## Practice catalog

An empty installation has no events. Add an optional offline `demo_events` command using the existing operator connection after first-admin setup. Insert only two fixed fictional choices and their common fictional fund, with audit records. Never update existing rows. This requires no new web privileges and cannot return purchases or change spending.

## Run and review

Follow [setup and first administrator provisioning](ACCESS.md#set-up-on-the-configured-mac). On this configured Mac, start PostgreSQL, run migrations and optionally add practice events using [the README commands](README.md#run-on-the-configured-mac). Sign in with a fictional member. Leave real financial information out of the project.

| Screen | What to verify |
|---|---|
| [Overview](docs/phase-04a/overview.png) · [phone](docs/phase-04a/overview-mobile.png) | `/account/` lists only your purchases. The total uses the latest revision of each purchase. The example has $32.00, $212.48 and $41.60, totalling $286.08. Returned purchases appear first. |
| [New purchase](docs/phase-04a/purchase.png) | `/purchases/new/` accepts an active event, purpose, contact email, positive CAD amount and receipt images. Select private stages, add new files or combine both. Check the amount and count before sending. **Submit and add another** saves immediately and starts a new form with the event and email. |
| [Correction](docs/phase-04a/correction-mobile.png) | `/purchases/<id>/correct/` opens only for an eligible returned purchase. Keep checked images, clear those to replace and select new ones. A fictional return fixture drives this example. |
| [Request history](docs/phase-04a/history-mobile.png) | `/purchases/<id>/` shows the result under the same reference. R-28 went from $32.00 to $30.00. The original two images and message are still accessible. Dashes mean no confirmed amount. |

Use JPEG or PNG under the [private storage limits](ACCESS.md). Invalid form fields and image validation errors preserve the entered text and valid checkbox selections. Reselect new files after an error. The pre-existing request size and multipart limits can reject an oversized request before form processing. If storage or commit fails, check the overview. Retry the original form if necessary. Starting a fresh form creates a different key. A stale correction must reopen the latest detail.

The six Finance screens remain read-only examples with fictional data. They do not receive these purchases. No real review, return, decision, budget change, payment, AI or export action is available. A reviewer’s existing evidence access remains active. [Permissions](ACCESS.md#phase-04a--member-access) and [transaction details](DATABASE.md#phase-04a--ledger-0012) explain the boundaries.

## Verification and resumption

Start with `git status -sb`, `git log -6 --oneline`, `scripts/postgres start` and `.venv/bin/python manage.py showmigrations ledger`. Checkpoint 6513525 fixes the Phase 03 issues, d4b5190 adds the transaction, 6ab0ebc connects the screens, a977d23 adds optional practice events and 00771c9 updates the member experience. Use the complete branch for testing.

- At 00771c9, `scripts/check` passed Ruff, Django configuration and migration checks, three database identities and 87 tests on disposable PostgreSQL. `scripts/check-bootstrap` passed fresh setup, rollback, upgrade, restart and missing-key recovery.
- [Service and HTTP tests](ledger/test_member.py) include restricted login, foreign identifiers, stale tickets, direct requests, invalid evidence, failed commit, simultaneous retries, competing corrections and competing purchases for one stage. The approved $41.60 + $212.48 example totals $254.08. A separate financial fixture checks that only a closed item exposes the final amount and shared reasons.
- [Portal regression](accounts/test_portal.py) exercises 125%, 150% and 200% root text sizes at 320, 900, 1100 and 1366 px on financial screens. [Member Chrome journey](ledger/test_member_browser.py) covers the same scales at 320, 390, 900 and 1366 px. Reproduce the gallery with `MEMBER_SCREENSHOTS=1 .venv/bin/python manage.py test ledger.test_member_browser`. Captures go to ignored `.local/04a/`. IDs and times vary.
- A separate manual check using two Django client sessions and the restricted app login on disposable PostgreSQL confirmed $37.10 → $35.10 with two images per revision. An exact retry returned the same reference, another open form got 409, and four foreign accesses got 404. The old image matched byte for byte. There was one submit audit and one correction audit. No private note appeared.
- Pending independent QA. Repeat the race and rollback cases, inspect grants, test the gallery on other devices and compare submission history with the [exercise](LEARNING.md#phase-04a--follow-one-dollar-through-a-correction). Physical phones, other browser engines, assistive technology, user studies, load testing and deployment remain unverified. Keep the draft unmerged. Future Finance work must coordinate request locks, fresh reviews, self-action exclusions, budget and fund locks, approval safeguards and settlement reconciliation.
