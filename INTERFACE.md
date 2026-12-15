# Interface and design

## Phase 04A · Working member pages

[Member walkthrough and gallery](PHASE04A.md) supersedes the member previews below. Phase 03 merged at `f6a9b1b`. Only the six Finance examples remain under `/preview/`. The other working routes retain their authorization boundaries.

The course prototype guides fields, business rules and navigation. The member workspace uses an original [campus print](templates/parts/burnaby.html), paper and navy colours, serif headlines and a receipt-shaped confirmation panel. The selected image count covers kept, private and new files. The server rechecks the complete set. Amber text and an explicit link mark returned purchases. Status never depends on colour alone. The mobile menu closes on Escape from either the toggle or a link. Financial rows respond to their container width. Preview values wrap and the VP view names claimant and verifier separately.

## Phase 03 · Historical design and verification

Branch `codex/phase-03` starts at verified main `6fcea2b`. This historical checkpoint is closed.

## Scope before implementation

Use the existing Django application and sessions. With debug off, serve only the named local stylesheet and script via fixed paths. Keep uploads outside the asset tree. No package, migration, new database grant, service or deployment change. Reuse the local sign-in, audited grant function and private storage. Keep account provisioning with the operator. Use authenticated read-only previews with fictional examples and fresh role checks. No financial endpoints or changes to [business rules](Milestone%200A%20-%20Requirements%20Assessment.md).

## Design review

Reviewed the BUS 362 report (especially pp. 21–36), slide walkthrough, original Figma prototype in presentation mode and instructor feedback locally. Keep the predictable member tracker, stable reference through correction, visible receipt version, manual verification beside evidence and drill-down from payee group to expense. The desktop spreadsheet queue has tiny columns and relies on row clicks. Use explicit links, a short queue and labelled rows at narrow widths. The original tracker assumes a cheque. Separate the decision and external outcome and explain both shortfalls. Only returned purchases allow edits. Rejection requires VP reopening.

Follow the instructor's reconciliation points. Show the Internal Log as the source for approved spending, a distinct draft requisition step, event limits and actual funding separately. No live exports, AI, university sign-in, institutional branding or email promises.

## Screens for review

Run the [local setup](README.md) and use separate browser sessions for fictional accounts. Use [provisioning](ACCESS.md#set-up-on-the-configured-mac) to create the first administrator and members. Grant Finance reviewer and Finance VP separately to two other members. The test accounts in screenshots disappear with the disposable database.

| Route | Access | What works |
|---|---|---|
| `/`, `/login/`, `/logout/` | Local | Connectivity check, local credentials and POST sign-out. Login attempt limits unchanged. |
| `/account/` | Member | Own staging count and next steps. No claim totals or inferred status. |
| `/receipts/`, `/receipts/<id>/` | Member | Batch validation, private staging, permitted evidence list and attachment downloads. Only the uploader sees a stage. Submitted evidence requires ownership or current Finance authority. |
| `/roles/` | Administrator | Active account directory, current grants, expiry in Vancouver time, required reason and confirmed revocation. PostgreSQL still enforces and audits each change. Provisioning stays offline. |

All routes below start with `/preview/`. A banner distinguishes fictional examples from working controls. Inputs are disabled and there are no financial forms. Each preview requires authentication and accepts GET and HEAD only. [The screen map](ledger/previews.py) checks current grants separately from menu visibility. Administrators and Django staff have no implicit Finance access.

| Preview | Audience | What to inspect |
|---|---|---|
| `purchase/`, `tracking/`, `correction/` | Members | One purchase per reference, item-level payment and shared reasons, retained revision alongside proposed changes. |
| `queue/`, `verification/` | Finance reviewer or VP | The queue doubles as the review dashboard. Open R-105, compare the replacement receipt with the request and distinguish member feedback from the private VP note. |
| `decision/` | Finance VP | R-106 separates the $2 reduction from the $3 event overrun. The VP may also verify independently. |
| `log/`, `payments/`, `budgets/` | Finance reviewer or VP | Follow CR-026 from two expenses through handoff. $140 requested, $130 approved, $125 paid. Confirm the $5 release against both the event and fund. |

These are fixed display examples, never loaded from financial tables or stored as user records. Submission, correction, review, decisions, budget maintenance, payment recording, exports and AI remain deferred. Keep the [2B safeguards](ACCESS.md) and the [transaction requirements](Milestone%200B%20-%20Technical%20Architecture.md) before enabling any workflow.

## Design system

- [Layout](templates/layout.html) supplies the page title, skip link and fixed assets. [Public pages](templates/public.html) use a local coastal illustration. [Authenticated pages](templates/base.html) group working tools and previews by role. Use [the shared fields](templates/parts/fields.html) for form labels, help and validation. The same [expense table](templates/preview/expenses.html) appears on both log and payment screens.
- [Styles](static/portal.css) use system fonts, a 1 rem base, tabular figures, a 70 rem reading area and 1–2 rem gaps. Pine anchors navigation, mint marks the current link and amber marks examples or exceptions. Every status includes words. Keep amounts right aligned and distinguish unknown payments from confirmed zero.
- At 880 px and below, Menu expands in the page. Escape returns focus. Financial rows stack with visible labels at narrow widths. Comparison panels stack below 1051 px. [JavaScript](static/portal.js) adds menu behaviour, error focus and selection checks. Without it navigation remains visible and the server still validates files. After upload errors reselect the files. Confirm storage in the library before retrying an uncertain save.
- Working actions use existing CSRF-protected POSTs. A successful change redirects to avoid refresh resubmission. A denied or unconfirmed save gives guidance without exposing database messages. The two fixed asset URLs never accept a file path from the browser.

## Project HQ gallery

| Area | Desktop | Phone |
|---|---|---|
| Access | [Sign in](docs/phase-03/login.png) · [Roles](docs/phase-03/roles.png) | [Sign in](docs/phase-03/login-mobile.png) |
| Member | [Overview](docs/phase-03/member.png) | [Private storage](docs/phase-03/receipts-mobile.png) · [Tracking preview](docs/phase-03/tracking-mobile.png) |
| Review previews | [Queue](docs/phase-03/queue.png) · [Verification](docs/phase-03/verification.png) · [VP decision](docs/phase-03/decision.png) | [Queue](docs/phase-03/queue-mobile.png) |
| Settlement previews | [Requisition](docs/phase-03/payments.png) · [Balances](docs/phase-03/budgets.png) | [Requisition](docs/phase-03/payments-mobile.png) |

## Verification and resume

At implementation commit `dbe36c8`, `scripts/check` passed Ruff, Django checks, migration consistency, three database identities and 74 tests on disposable PostgreSQL. Eight new tests cover access, failed changes, preview boundaries, assets and a Chrome journey. The three browser journeys cover widths from 320 to 1366 px, keyboard menu operation, sign-in errors, upload recovery, no-script navigation, downloads, role changes and financial table totals. Initial browser review caught intercepted assets and a mobile menu whose links stayed visible. Both have regression coverage. The separate `scripts/check-bootstrap` disposable cluster passed recovery checks.

Manual check with the restricted web identity on disposable PostgreSQL used the administrator UI and a second persistent Django client session. Before grant, during review access and after revocation respectively, the queue returned 403/200/403 and another owner's submitted image returned 404/200/404. Their private stage always returned 404. The VP page always returned 403. The temporary server and database were removed.

Resume with `git status -sb`, `git log -5 --oneline`, `scripts/postgres status` and `scripts/check`. Run `PORTAL_SCREENSHOTS=1 .venv/bin/python manage.py test accounts.test_portal` separately to reproduce fictional captures in ignored `.local/03/`. Review only selected screenshots before copying them into the gallery. Keep original academic sources, local database files and uploads out of Git.

Independent QA and Project HQ approved Phase 03. Recheck the authorization matrix and evidence isolation before merge. Chrome viewport checks do not cover physical phones, other browser engines, assistive technology or user studies. No deployment, load test or live financial workflow was attempted. See [practice exercises](LEARNING.md).
