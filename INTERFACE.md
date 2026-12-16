# Interface and design

## Design and usability standard

Apply this standard to every phase. Deliver the strongest functional and visual result reasonably achievable within the approved scope. Fix obvious usability problems in the same change. Record specific limitations that remain and why.

- Start with the task for each role. Make the next action easy to find. Put the relevant status, amount and reason together. Label previews and keep working controls distinct.
- Reuse navigation, forms, typography and spacing. Prefer neutral surfaces in light mode and clear contrast in dark mode. Reserve colour and elevation for hierarchy, selection and action. Keep campus art on entry pages. Remove redundant text and decoration.
- Use short, natural language a student or Finance reviewer can act on. Say what happened, what was saved or shared, and how to recover. Never imply a successful save if the outcome is uncertain.
- Show units, scope and accurate totals from authoritative records. Pair charts with readable figures. Make filters visible and reversible. Keep unknown amounts distinct from zero.
- Prevent avoidable mistakes, preserve valid entries and provide a way back. Keep sensitive actions deliberate. Enforce ownership and permissions on the server.
- Inspect rendered pages with fictional data in both themes, on desktop and mobile, at enlarged text sizes and with keyboard navigation. Verify focus, reduced motion, empty, success, validation and access-denied states. Check adjacent screens after shared changes. Refresh representative captures in the existing gallery.

## Phase 04C · External payment records

The [payments workspace](docs/phase-04c/README.md) replaces the final preview. Use a separate expense selection for each payee. Keep references, status, original approvals and actuals visible above the current action. An em dash means an amount is unknown. Zero requires evidence. Finance can compare the exact allocation against the confirmed total before saving. A mismatch leaves the payment open. An explicit hold preserves an optional reported total for investigation.

Payment history keeps cancelled groups visible. The Internal Log links each expense to its active or final group. Member status reflects each purchase's own allocation. Private activity notes stay off the member screen. Receipt preview buttons keep focus during loading, success and failure.

## Phase 04B · Finance workspace

This section supersedes earlier preview descriptions. The [Finance gallery](docs/phase-04b/README.md) covers live role-specific screens. Only Payments preview remains fictional and read-only. The existing theme selector, mobile menu and member workflow stay in place.

- The default queue shows outstanding Finance work oldest first. Each stage filter shows request count and requested dollars. Return to Awaiting Finance to reset. A verified purchase opens its decision controls for VPs. Rejected requests stay accessible through their own filter.
- Compare submitted details and revision-relative image links beside verified fields. View image uses the private download endpoint. Download stays available without scripting. Member messages are separate from Finance notes. A VP can see the verifier, warning resolutions and earlier evidence.
- The approval projection shows the event and selected fund after the proposed amount, using exact integer cents. Changes to amount or funding clear confirmation. Errors keep the form available and require fresh VP confirmation. Overspending has a text label as well as a colour cue.
- Budget meters represent reserved plus spent against allocation. Zero limits and overruns use the figures directly. The Internal Log distinguishes outstanding reservations, original approvals and confirmed payments. Member tracking labels approval as pending payment.

## Phase 04A · Product review

[All 26 screens and states in light and dark](docs/phase-04a/README.md) · [Member walkthrough](PHASE04A.md) · [Access rules](ACCESS.md#phase-04a--member-access)

Phase 03 merged at `f6a9b1b`. This review supersedes the historical screens below. Submission, tracking, correction, private uploads and administrator role changes use local records. The six Finance screens are labelled **Design preview** and contain fixed fictional examples. No financial decision or settlement can be made here.

### What changed after independent QA

At `99ac070` a member could see one image number in history and a permanent file number during correction. [The regression](ledger/test_member.py) creates unrelated files first, then keeps image 2 as image 1 of the next revision. A previous download still returns the original bytes under the original revision label. See [the corrected retry diagram](Milestone%200B%20-%20Diagrams.md).

The visual audit found three competing layouts for entry, member and Finance work. The illustrated account header consumed space needed for corrections. Sample field boxes implied editing, and the same emphasis across example panels obscured differences between amounts. A first pass at the new register exposed another problem. At desktop width, the return message could leave just one character per line for the amount. [The shared layout test](ledger/browser_checks.py) now checks the rendered lines of the sample amounts as well as overflow.

### Research and application

- In [Mercury’s interactive demo](https://demo.mercury.com/transactions) I compared the home view with the loaded transactions list and its controls. [Mercury’s transaction design notes](https://mercury.com/blog/updated-transactions-page) explain the focus on finding and working with transactions. Here the purchase purpose is the link, its reference and event are secondary, dates line up and CAD amounts share a right edge. Only the owner’s rendered rows are searchable. The total always describes the full set.
- [Ramp’s submission guide](https://support.ramp.com/submitting-reimbursements/) and [review workflow](https://support.ramp.com/hc/en-us/articles/360059886634-Reviewing-reimbursements) connect evidence and review to one expense. The published interface places supporting details near decisions. Here the receipt summary updates with event, amount and image count. A return message sits beside its correction link. The verification example pairs one receipt with the discrepancy.
- [Linear’s design comparison](https://linear.app/now/behind-the-latest-design-refresh) shows the effect of quieter icons and a more legible navigation hierarchy. One role-aware rail now uses a common mark, current location and restrained section headings. [Stripe’s search examples](https://docs.stripe.com/dashboard/search) informed lookup by recognizable purchase details. No search service or query language is needed.
- [Nielsen Norman Group’s review of AI prototyping](https://www.nngroup.com/articles/vague-prototyping/) highlights the limits of generic prompts and the value of specific references and realistic data. The audit used task questions. Can the owner find a return, identify the requested image and understand the new total? Can a reviewer tell a reduction from an overrun? These questions guided removal of repeated decoration and the choice of test cases.
- Mercury was accessible as a demo. Ramp and Linear were reviewed through their published product images and documentation. No private accounts or product assets were used. The BUS 362 prototype still informs the workflow and required fields.

### Visual identity and behaviour

[SFU Burnaby](https://www.sfu.ca/campuses/burnaby.html), the [Academic Quadrangle reference](https://www.sfu.ca/fs/campus-maps/directory-of-buildings/academic-quadrangle.html) and [SFU brand guidance](https://www.sfu.ca/communicators-toolkit/brand.html) informed an original [courtyard drawing](templates/parts/burnaby.html). The raised wings, repeating windows, concrete supports, reflecting pool and mountain backdrop locate the entry pages. The night palette changes the sky, window light and water. Keeping this to a single replaceable template leaves the working screens independent of any campus. Reimburse is an independent project. No institutional mark, photograph or endorsement is used.

The **Colour theme** selector sits beside the public wordmark. Once signed in, open **Account settings** below the navigation to change the theme or sign out. On a phone open **Menu** first. Escape closes settings and returns focus to the account. A second Escape closes the phone menu. The selector offers **Auto**, **Light** and **Dark**. Auto follows the device. A manual choice saves only the appearance locally for this browser and site, including across sign-out. Auto clears it. If storage is blocked, the current page still responds. Without JavaScript the device scheme applies and the navigation and all form submissions work. The optional search, selection feedback and running summary need JavaScript.

[Shared styles](static/portal.css) use system type, tabular figures, pine, copper and muted rules. Status uses words and shapes. The live summary groups the amount, event and five image slots above the submit actions. A selected file changes the upload area and fills a slot. The count is also available as text. Financial tables stack at 44 rem of available space with labels and totals intact. Field errors have focus and an explanation. Native inputs, the skip link, Escape on mobile and reduced-motion settings remain available. Submitting shows a busy indicator until navigation. Successful writes redirect. There is no artificial loading delay.

The final pass removes repeated breadcrumbs, step numbers and duplicate messages. When multiple statuses exist, the status key doubles as a keyboard-accessible filter. The ring shows each status’s share of requested dollars. The [owner query](ledger/member.py) sums integer cents on latest revisions and formats each subtotal. Only arc geometry uses approximate arithmetic. Filtering leaves the full total intact. Selecting a status again clears the filter. Without JavaScript the counts, amounts and all records remain visible.

### Surface and type

The sidebar floats above the desktop and becomes a compact menu on phones. A top highlight and a short lower shadow distinguish the selected navigation item from the surrounding surface. Focus has its own outline, so the current page and the next keyboard target are distinguishable. The sign-in form, search and purchase fields have inset edges. Buttons lift one pixel on hover and depress when pressed, with motion disabled under reduced motion.

Typography uses size, spacing and weight without shadows. The light theme uses neutral greys and white, with pine reserved for actions and emphasis. The [shared stylesheet](static/portal.css) gives tables and summaries a single raised surface each. This pass adds no new instructions, widgets or runtime dependencies.

### Verification and limits

The [gallery](docs/phase-04a/README.md) is the screen inventory. Rebuild with `MEMBER_SCREENSHOTS=1 scripts/check`. This writes both palettes to ignored `.local/04a/` and `.local/04a/dark/`. Dates and identifiers can vary. Review captures before copying them into documentation.

The [portal](accounts/test_portal.py) and [member](ledger/test_member_browser.py) journeys inspect 320, 390, 900, 1100 and 1366 px widths at 100%, 125%, 150% and 200% root font size. They cover keyboard filtering, Escape and focus, validation, theme persistence and recovery. Additional checks use reduced motion and disabled scripting. Chrome screenshots are evidence for these fixtures. Physical devices, other engines, older browsers without CSS light-dark() or container queries, screen readers, unusually long real-world lists and formal usability studies are unverified. This is a local demonstration with fictional data. Targeted independent QA and Project HQ approval are pending.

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

## Phase 05 · Comparing suggestions

[Desktop](docs/phase-05/desktop.png) · [Phone in dark mode](docs/phase-05/phone.png). The simulated response misreads the total and omits tax. Read receipts opens the current images, keeps the editable form available and labels each suggestion. Fill empty fields preserves typed values and clears confirmation. Read again replaces only the hints. Without scripting or a provider, use the existing verification form.

## Phase 06 · Reports

[Desktop](docs/phase-06/desktop.png) · [Phone](docs/phase-06/phone.png). On small screens the unfiltered report opens with totals first. Expand Filters to narrow the results. Applied filters stay visible after submission. The CSV includes every matching page. Use View purchases to skip the breakdowns.

## Phase 07 · Recovering from a mismatch

[Member overview](docs/phase-07/overview.png) · [Phone allocation error](docs/phase-07/allocation.png). The overview groups **requested** dollars by status. Open the purchase for the actual reimbursement. A failed final payment keeps amounts and reasons, focuses the error and clears the final confirmation even without scripting. Recheck the evidence before confirming. Signing out clears open review images and suggestions in other tabs when BroadcastChannel is available. Close other tabs on a shared Mac.
