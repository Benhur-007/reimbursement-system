# Phase 04A · Member purchases

[All desktop and mobile screenshots](docs/phase-04a/README.md) · [Research and design decisions](INTERFACE.md) · [Draft PR #5](https://github.com/Benhur-007/reimbursement-system/pull/5)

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
| [Overview](docs/phase-04a/overview.png) · [phone](docs/phase-04a/overview-mobile.png) | `/account/` lists only your purchases. The total uses the latest revision of each purchase. The example has $32.00, $212.48 and $41.60, totalling $286.08. Returned purchases appear first. Select a status to filter. The full total stays visible. |
| [New purchase](docs/phase-04a/purchase.png) | `/purchases/new/` accepts an active event, purpose, contact email, positive CAD amount and receipt images. Select private stages, add new files or combine both. Check the amount and count before sending. **Submit and add another** saves immediately and starts a new form with the event and email. |
| [Correction](docs/phase-04a/correction-mobile.png) | `/purchases/<id>/correct/` opens only for an eligible returned purchase. Keep checked images, clear those to replace and select new ones. A fictional return fixture drives this example. |
| [Request history](docs/phase-04a/history-mobile.png) | `/purchases/<id>/` shows the result under the same reference. The example went from $32.00 to $30.00. The original two images and message are still accessible. Dashes mean no confirmed amount. |

Use JPEG or PNG under the [private storage limits](ACCESS.md). Invalid form fields and image validation errors preserve the entered text and valid checkbox selections. Reselect new files after an error. The pre-existing request size and multipart limits can reject an oversized request before form processing. If storage or commit fails, check the overview. Retry the original form if necessary. Starting a fresh form creates a different key. A stale correction must reopen the latest detail.

The six Finance screens remain read-only examples with fictional data. They do not receive these purchases. No real review, return, decision, budget change, payment, AI or export action is available. A reviewer’s existing evidence access remains active. [Permissions](ACCESS.md#phase-04a--member-access) and [transaction details](DATABASE.md#phase-04a--ledger-0012) explain the boundaries.

## Verification and resumption

Start with `git status -sb`, `git log -6 --oneline`, `scripts/postgres start` and `.venv/bin/python manage.py showmigrations ledger`. Checkpoint 6513525 fixes the Phase 03 issues, d4b5190 adds the transaction, 6ab0ebc connects the screens, a977d23 adds optional practice events and 00771c9 updates the member experience. The follow-up at `b85b8b1` fixes receipt numbering and retry documentation. Checkpoint `2839158` adds the shared interface, colour themes and browser checks. The usability pass at `ddf1b54` simplifies the pages, adds interactive status subtotals and highlights the selected images. At `2919795`, raised navigation and tactile controls share styles across both themes. At `d8648dc`, Account settings groups theme and sign-out. The purchase list shows the active filter and result count. Compare [desktop account settings](docs/phase-04a/dark/navigation.png) with [the expanded phone menu](docs/phase-04a/dark/navigation-mobile.png). Use the complete branch for testing.

- At `2839158`, `ddf1b54`, `2919795` and `d8648dc`, `scripts/check` passed all 88 tests, Ruff, configuration, migration and database role checks. `scripts/check-bootstrap` passed on a fresh cluster including recovery. The extra regression checks revision-relative numbering when permanent file IDs differ. The two-session check also verified the revision-specific filename and denial of foreign access through that route.

- At 00771c9, `scripts/check` passed Ruff, Django configuration and migration checks, three database identities and 87 tests on disposable PostgreSQL. `scripts/check-bootstrap` passed fresh setup, rollback, upgrade, restart and missing-key recovery.
- [Service and HTTP tests](ledger/test_member.py) include restricted login, foreign identifiers, stale tickets, direct requests, invalid evidence, failed commit, simultaneous retries, competing corrections and competing purchases for one stage. The approved $41.60 + $212.48 example totals $254.08. A separate financial fixture checks that only a closed item exposes the final amount and shared reasons.
- [Portal regression](accounts/test_portal.py) and [member Chrome journey](ledger/test_member_browser.py) share [layout checks](ledger/browser_checks.py). Run `MEMBER_SCREENSHOTS=1 scripts/check` to regenerate the gallery in ignored `.local/04a/`. IDs and times vary.
- A separate manual check using two Django client sessions and the restricted app login on disposable PostgreSQL confirmed $37.10 → $35.10 with two images per revision. An exact retry returned the same reference, another open form got 409, and four foreign accesses got 404. The old image matched byte for byte. There was one submit audit and one correction audit. No private note appeared.
- Pending independent QA. Repeat the race and rollback cases, inspect grants, test the gallery on other devices and compare submission history with the [exercise](LEARNING.md#phase-04a--follow-one-dollar-through-a-correction). Physical phones, other browser engines, assistive technology, user studies, load testing and deployment remain unverified. Keep the draft unmerged. Future Finance work must coordinate request locks, fresh reviews, self-action exclusions, budget and fund locks, approval safeguards and settlement reconciliation.

## Closed

Independent QA and Project HQ approved dca08e2 with 88 passing tests and no blockers. PR #5 merged at 31b6cc4 with an identical tree. The synchronized main passed scripts/check including all 88 tests. Browser coverage uses local Chrome. Owner usability review remains pending. Multiline search carries into the first 04B checkpoint. Finance and payments were previews at this boundary.
