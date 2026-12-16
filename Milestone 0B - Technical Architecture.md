# Milestone 0B · Technical architecture

**Core architecture approved · 14 December 2026**

[Business rules and examples](Milestone%200A%20-%20Requirements%20Assessment.md) · [Editable diagrams](Milestone%200B%20-%20Diagrams.md) · [Original overview image](Milestone%200B%20-%20System%20Diagram.png)

## 1. What the app needs

| Layer | Choice and purpose |
|---|---|
| Required application | Python, Django, Django templates, HTML, CSS and small JavaScript enhancements. One web app handles forms, accounts, permissions and business rules. Regular forms work before any REST exercise. |
| Required storage | PostgreSQL for authoritative financial data. A private folder for receipt files. Django checks access and stores file references. Back up and restore both together. |
| Development workflow | Git checkpoints, GitHub pull requests and automated checks, Django tests, Ruff and Playwright. Codex helps explain, implement and review changes. These do not run the reimbursement service. |
| Learning and design tools | DBeaver for visual inspection and SQL, Postman for REST, Excel, Power Query and Power BI for reporting where available. Figma for tricky screens. The app runs without them. |
| Later or optional | AI analysis after the manual workflow passes. Optional Sheets export, Power Automate, SharePoint, Jira and cloud hosting. No additional platform, paid API or cloud account required to start. |

Keep one deployable application. The browser sends forms to Django. Django applies the same rules to browser actions and later API requests. Only the application writes operational records. Keep the learning database connection read-only. The earlier [Python 3.13 and Django 5.2 LTS](https://docs.djangoproject.com/en/5.2/faq/install/) and [PostgreSQL 17](https://www.postgresql.org/support/versioning/) choices are starting points. Check supported patches at setup. Revisit [Django support](https://www.djangoproject.com/download/) before upgrades.

**Why this scope works.** Templates avoid a second frontend build. PostgreSQL can lock rows during simultaneous approvals. The private folder keeps setup small for one server. Revisit storage only if we move to multiple servers. The local manual path needs no paid services. Check API costs, any licences and hosting prices before opting in.

## 2. Records and controls

| Records | Relationships and constraints |
|---|---|
| Account, role grant | One account can have several dated grants. Keep grantor, role, expiry or revocation. Restrict grants to designated administrators. Prevent self-promotion and removal of the last administrator. |
| Event budget, funding source, category | Each event and term has a limit and default fund. A fund has a term and opening balance. Link actual funding to the approved expense. Retain inactive values for history. |
| Request, revision, receipt image | One owner and stable request ID per purchase. Each numbered revision saves event, purpose, contact, requested cents and submission time. One or more ordered image rows belong to that revision. An unchanged image can reuse its immutable private file key within the same request. Never overwrite evidence. |
| Review, flag, decision | Review the exact revision and image set. Record verified merchant, date, category, reviewer and flag resolutions. At most one VP decision per review. Capture actor, time, outcome, reasons, balance checks and overrun justification. |
| Approved expense | One per approved request. Both request and approving decision are unique and must match. Store approved cents, fund and approval date here. The Internal Log reads these rows. |
| Payment group, group item, payment event | One payee and method per group. A group item links one approved expense and holds its final actual cents and shortfall reason. The group holds the separately confirmed external total, reference and completion date. Events retain status, evidence reference, actor and time. |
| Audit event, access log | Append old and new values, actor, reason, time and affected record. Log reads separately. Finance may inspect history. The running app cannot rewrite it. Keep receipt contents, passwords and keys out of logs. |

### Three changes that must succeed or fail together

Use a database [transaction](https://docs.djangoproject.com/en/5.2/topics/db/transactions/) for each action below. Include the history entry. [Lock affected records](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#select-for-update) in a consistent order during financial changes so simultaneous actions cannot spend the same balance twice.

1. **Submit one purchase.** Validate all images first. Use a unique submission key per owner and action, reused on retries. Save the request or new revision with every image reference. Confirm success before clearing the form. Retrying one failed purchase cannot duplicate its neighbour. File writes sit outside database transactions. Stage files privately and clean up unreferenced files after failure, checking old revisions first.
2. **Approve.** Recheck role, ownership, status, latest review, warnings and available budget and fund. If balances changed, show the new figures before confirmation. Require separate reasons for a reduction and an overrun when both apply. Save the decision, approved expense and status together. Reject a stale review or repeat approval.
3. **Group and settle.** At draft creation, lock eligible expenses and enforce one unreleased group item per expense with a database uniqueness rule. Keep cancelled links as released history. At closure, check method, payee, evidence and every allocation again. Require all actual amounts, reasons for each shortfall and an exact match between their sum and the external total. Save allocations, final status and any budget release together. Retrying cannot release funds twice.

**Example.** For the $130 approved group, $125 confirmed with allocations of $85 and $40 closes successfully. A total of $124 fails. If the split is unknown, Finance records the reported total and waits for evidence. Place mismatches on hold. Resume the existing submission after reconciliation without submitting a second payment.

## 3. Permissions and workflow

Use [Django sessions and roles](https://docs.djangoproject.com/en/5.2/topics/auth/default/). Check active privileges, record ownership and the permitted transition on every request, including file downloads and API calls. Administration alone grants no financial access. Restrict role management to an audited screen. Keep private notes out of member responses.

- **Request.** Finance or VP verifies the latest revision. Only the VP decides. The same VP can do both with separate audit events. A member edits only when correction is requested. Reopening a rejection is VP-only. Internal approval stays locked through external delays or refusal.
- **Payment.** Finance or VP groups expenses for one payee. Require a unique cheque requisition number before submission or a description for Other. Cheque receipt by Finance precedes handoff. E-transfers and other methods use external confirmation. Hold uncertain outcomes. Only a cancelled draft or confirmed stopped and unpaid submission allows regrouping. A documented final refusal can close the unpaid items at zero. A closed group never releases its items.
- **Member view.** Display decision and payment progress separately. Show each item’s own requested, approved and final amount with shared reasons. Derive Paid in full, Paid at reduced amount or Closed unpaid by comparing actual to approved. A missing amount remains pending.

[Protect forms and sessions](https://docs.djangoproject.com/en/5.2/topics/security/) and limit sign-in attempts. [Validate uploads](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) by decoding JPEG or PNG, bounding dimensions and stripping metadata. Proposed limits are five images, 5 MB each and 15 MB combined per purchase. Use private random filenames. Keep secrets outside Git. Use separate privileges for database structure changes.

## 4. Reconciliation and reporting

Use integer CAD cents. Show dates in Vancouver time. Build the comparison export with **one row per purchase**. Select the approved revision when approved, otherwise the latest submission. Include stable IDs, statuses and separate dates. Join only a final allocation for actuals. Adding all receipt, history or cancelled rows to a report would multiply amounts.

| Question | Calculation |
|---|---|
| What happened to a set of approved claims? | For the same claims, requested minus approved = internal reductions. Approved = open approved amounts + final actuals + final external reductions. Exclude rejected claims from this calculation and show them separately. |
| How much was approved or paid this month? | Filter approvals by approval date and payments by completion date. Different groups may be involved. Their difference alone cannot measure reductions. |
| What budget remains? | Limit minus open approved amounts minus completed actuals. Apply the same rule to the charged fund. Derive remaining balances from records. A final shortfall frees capacity on the settlement date without rewriting historic approvals. |

Keep missing actuals blank. Record zero only for documented final nonpayment. Never add group totals to individual payments. Offer a [spreadsheet-safe CSV](https://community.owasp.org/attacks/CSV_Injection) with permitted fields. Sheets, Excel and dashboards are downstream copies only.

## 5. Learning and delivery sequence

| Stage | Hands-on exercise and proof |
|---|---|
| 0C · Foundations | After authorization, set up local tools, a private repository, isolated dependencies and checks. Make a small Git commit, inspect its changes and explain how to undo it. Establish a separate test database. |
| Requests and evidence | Submit two purchases, one with two images. Correct just one. In [DBeaver](https://dbeaver.com/docs/dbeaver/ER-Diagrams/), trace the relationships. Write a [SQL query](https://dbeaver.com/docs/dbeaver/SQL-Editor/) to count purchases versus images and explain the difference. |
| Decisions and settlement | Manually run the $140 → $130 → $125 case. Try an unauthorized reopening, concurrent approvals, failed allocation and cancelled group. Show the history and verify balances. This manual path must pass without AI. |
| REST practice | Add a small local JSON interface to the existing rules. In [Postman](https://learning.postman.com/docs/tests-and-scripts/write-scripts/test-scripts/), GET an owned request, then POST a correction with the signed-in session and form protection. Check success, another member’s 404 and a stale revision’s 409. Keep session secrets local. No second backend or API framework required. |
| Reporting | Reconcile the same purchases in SQL and an Excel pivot table. Use [Power Query in Excel for Mac](https://support.microsoft.com/en-us/excel/import-and-shape-data-in-excel-for-mac-power-query) if available to refresh the export. With Windows access, build a [Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop) chart of approved versus actual by event. Otherwise reproduce it in a spreadsheet or SQL. |
| Legacy migration | In a disposable database, map ten fictional spreadsheet rows to the new fields. Use the source ID to prevent repeat imports. Include one duplicate and one unknown fund. Expect eight accepted and two exceptions. Compare IDs and all three sums with the accepted source rows, explain exclusions and rerun with zero new records. Practise restoring the starting copy. |
| AI evaluation | Test the same labelled fictional purchases manually and with one candidate model. Record field accuracy, missed warnings, failures, response times, reviewer minutes and cost per purchase including retries. Decide whether it helps before further integration. |

**Keep AI replaceable.** Later, isolate one provider call behind a single receipt-analysis function. Choose the model in configuration. Pass the current fictional images and allowed categories. Return common draft fields, warnings or a failure. Keep provider, model, revision, duration and usage with each attempt. Treat receipt text as untrusted data. Validate totals and categories locally, ignore stale results and allow manual review on any failure. Start with simulated responses, then one approved provider. Defer a second integration until needed.

## 6. Quality checks throughout

Before each feature, trace effects on permissions, old data, reports, diagrams and failure recovery. Identify dependencies, likely rework and the simplest reversible choice. Write expected outcomes first. Use short branches and small commits. Commit reviewed [schema migrations](https://docs.djangoproject.com/en/5.2/topics/migrations/) alongside changes. Exclude original references, uploads, credentials and database copies.

On each pull request run [Ruff](https://docs.astral.sh/ruff/), [Django tests](https://docs.djangoproject.com/en/5.2/topics/testing/overview/) on temporary PostgreSQL and [Playwright](https://playwright.dev/python/docs/intro) browser checks. Cover authorization, amount limits, stale evidence, retry safety, concurrent actions and reconciliation. Use simulated AI in automated tests.

Have a peer independently check the rules and results when available. For solo work, use a fresh Codex review, identify it as AI review and personally reproduce the riskiest case. Resolve findings, add regression tests, rerun checks and update the diagrams before merging. Verify backup restoration and [deployment settings](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) before any optional live demo.

**0C.3 update.** See the [verified local foundation](Milestone%200C.3%20-%20Foundation.md) for installed versions and current scope. Budget release, final zero-payment handling and upload limits remain working assumptions.

## 2B implementation boundary

See [local identity and evidence](ACCESS.md) for the implemented permissions, limits and verification. The web login can stage new references, record access and use a restricted role-change function. Existing financial and evidence records remain protected against web edits. Future submission must atomically bind the authenticated member's staged evidence to the correct request and revision. Recheck the count and total size across all selected stages then. Updates, reviews, approvals and payments remain disabled pending authorization, serialization and balance checks.

**2B image preservation.** Keep decoded 16-bit grayscale PNG samples at their original depth. Reject a 16-bit grayscale transparency key until supported. Continue stripping metadata, validating decoded dimensions and verifying stored bytes on delivery.

**2B authentication corrections.** Throttling uses the login form's username conversion before case folding. A process-local lock covers admission, expiry and success accounting, leaving verification outside the lock. Separate five-minute limits apply to names and addresses. Multiple worker processes would require coordinated state before deployment. A verified outdated password uses a second restricted database identity for one conditional update via [a security definer function](https://www.postgresql.org/docs/17/sql-createfunction.html). See [setup and upgrade checks](ACCESS.md). No direct account permissions were added.

## Phase 04A implementation

[Member submission](ledger/submission.py) and [owner views](ledger/member.py) now implement the first transaction above using the existing evidence store, signed Django forms and [ledger 0012](DATABASE.md#phase-04a--ledger-0012). A direct upload uses the same private staging rules inside the purchase transaction. Existing stages and the current revision’s unchanged evidence may be selected together. Only the latest revision per purchase contributes to the dashboard. A closed allocation is the only source of a final reimbursement. The [updated diagrams](Milestone%200B%20-%20Diagrams.md) distinguish live member paths from planned Finance actions. The remaining approval and settlement transactions are still mandatory before those writes.

## 04B implementation

The [04B guide](PHASE04B.md) and [database notes](DATABASE.md#phase-04b--ledger-0013) supersede earlier deferred submission and Finance statements. Django renders signed forms over the existing tables. The database serializes Finance writes and checks grant, revision and balances inside the transaction. Browser projections use integer cents for feedback only. The [editable diagram](Milestone%200B%20-%20Diagrams.md) shows the lock order and retry paths. Payment state diagrams describe future work.

## 04C implementation

[Payment records](PHASE04C.md) supersede earlier payment deferrals. Server-rendered payee selections carry signed expense versions. A payment form carries the group and latest event. The database verifies current versions under locks, including after cancellations and holds. The only new write path is record_payment. See [transaction details](DATABASE.md#phase-04c) and the [editable sequence](Milestone%200B%20-%20Diagrams.md). The browser shows exact provisional reconciliation in cents and Django and PostgreSQL independently enforce final allocation. No payment API or background task is involved.

## Phase 05 · Optional verification draft

The [Finance suggestion endpoint](ledger/analysis.py) checks the signed review state and current authority before analysis and again before returning fields. It passes verified image bytes and the active category list to one configured adapter. No locks span inference. At delivery, a shared lock coordinates with change_access and a row lock coordinates with session deletion. Recheck the stored login, account authentication hash, exact active Finance grant IDs and signed review state before appending the outcome. Ledger 0017 records attempt metadata with the ordered image IDs. The private response expires with the page. Only the separate signed verification action writes reviewed values. See the [evaluation guide](PHASE05.md).

## Phase 07 · Local verification

[Pending requests](Milestone%200B%20-%20Diagrams.md#7-pending-private-requests) extend the report and OCR boundary to private pages, evidence and changes. The local demonstration will use the existing Python environment, PostgreSQL 17 utilities and loopback server in a fresh temporary directory. Restore checks will use a second disposable cluster and a separate private receipt tree. No dependency, permanent service, production setting or migration change.
