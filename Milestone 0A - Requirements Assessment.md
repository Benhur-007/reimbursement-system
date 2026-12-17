# Milestone 0A · Reimbursement requirements

**Final baseline, revised at 0B · 14 December 2026**

An independent learning and portfolio project inspired by Ascend SFU. Use only fictional users, receipts and financial records throughout. No interviews, institutional access or organizational rollout required.

## The problem and the goal

Members handed Finance paper receipts. Finance photographed them, uploaded them to Drive, retyped details into Sheets and tracked cheque requisitions manually. Members had to ask for updates. The course study identified risks of lost evidence, duplicate entry and errors. It did not measure their frequency.

Members should see what happens next and understand every reduction. Finance should be able to trace each dollar from evidence to decision to payment. The entire workflow must work manually before AI is introduced.

## Agreed behaviour

| Person | What they can do |
|---|---|
| Member | Submit an event, purpose, contact, requested amount and one or more receipt images for each purchase. Enter several purchases conveniently. Get a separate reference, status and decision for each. View only their own evidence, amounts, shared reasons, latest update and next step. |
| Finance reviewer | Compare the current request with all its evidence, resolve warnings, verify details manually, return it for correction with a reason or forward it to the VP. Separate member messages from private notes. |
| Finance VP | Verify and decide independently or use a Finance review. Record both actions. Choose funding, justify budget overruns and explain reductions. Reject with a reason. Only an authorized VP can reopen a rejection. |
| Finance staff, including VP | Group eligible approved expenses by payee. Create cheque requisitions. Record external outcomes, method, actual payment and differences per expense. Report from internal records and optionally export to Sheets. |
| Authorized administrator | Assign and revoke Finance and VP privileges. Record each change. Membership alone grants no Finance access. |

**Corrections preserve history.** A member can change a returned purchase and resubmit under the same ID. Keep the earlier amounts, images, notes and decisions. A new revision requires fresh review. Retrying a submission must not create another request. Flag similar purchases for human review without exposing another member’s ID.

**Financial boundary.** SFSS decisions and payments happen externally. Finance records cheque, e-transfer or another named method. The app never sends money or stores banking credentials. One request produces at most one approved expense. A payment group combines expenses for tracking and never creates new spending.

**AI comes later.** It may extract merchant, date, subtotal, tax and total, suggest an allowed category and highlight uncertain values. Humans verify and decide. AI cannot change status, remove duplicates or grant approval. Keep valid submissions accessible during outages. Preserve form entries on invalid uploads.

## Three amounts for one purchase

| Amount | Meaning | Required explanation |
|---|---|---|
| Requested | Amount submitted by the member on the relevant revision | Preserve previous versions when corrected. |
| Internally approved | Amount authorized by the VP | If lower, record the VP’s reason. Rejection creates no approved expense. |
| Actually reimbursed | Final amount Finance confirms the member received for that purchase | If lower than approved, record the external reason separately. A blank amount means unresolved. |

**Worked example in CAD.** A member submits two purchases in one sitting. Finance later groups the approved expenses into one payment.

| Purchase | Requested | Approved | Actual | Explanation |
|---|---:|---:|---:|---|
| Supplies | $100 | $90 | $85 | VP excluded $10 of personal items. The external payer excluded a $5 delivery charge. |
| Printing | $40 | $40 | $40 | Paid in full. |
| **Total** | **$140** | **$130** | **$125** | **$10 internal reduction and $5 external reduction.** |

Finance must account for the whole $125 before closing. If only the group total is known, keep it on hold until the allocation is confirmed. A final reduction leaves no outstanding installment. Never infer how a shortfall was distributed.

## Working defaults and scope limits

These resolve open cases for the first version. They are project choices, not Ascend or SFSS policies.

- **Entry.** One club, CAD, one purchase, owner/payee, event, category and funding source per request. “Submit and add another” carries forward the event and contact only. Each successful purchase saves independently. Defer batch editing, split funding and installment payments.
- **Limits.** Approvals must be positive and no higher than requested. Correct an understated request first. Actual amounts range from zero to the approved amount. Confirmed final nonpayment needs evidence and a reason. A delay or refusal under review stays open. Defer refunds and reversals.
- **Budgets.** Warn and require a VP justification if an approval exceeds the event budget or funding balance. Reserve approved amounts while open. At final settlement release only the confirmed shortfall. Keep the original approval in reports.
- **Authority.** No Finance action on one’s own claim, including through a group. Another authorized VP handles a VP’s claim. Administrators cannot promote themselves. A VP maintains budgets, categories and funds. Reopening requires a reason and returns the claim for correction.
- **Boundaries.** Use local accounts and in-app notices. Defer SFU sign-in, email automation and direct Sheets integration. Leave receipt-age limits, duplicate windows and attendance rules out until needed.

## Course conflicts resolved

| Issue | Project rule |
|---|---|
| Instructor · UC-03 and FR-15 use Sheets while the data flow diagram uses internal records | The database is authoritative. Exports go one way. Report approvals and reimbursements separately. |
| Instructor · Missing cheque creation process | Finance selects eligible items for one payee, creates a draft, records a unique requisition number before submission and tracks receipt and handoff. |
| Instructor · Missing Event Budget and Funding Source records | Link the purchase revision to its event budget and the approval to the fund actually charged. |
| The prototype conflates rejection and correction, assumes separate reviewers and mixes payment methods | Distinct return and rejection paths, independent VP review with an audit trail and explicit method tracking. |

## Acceptance checks

1. Reconcile the example above and the original $41.60 + $212.48 = $254.08 full-payment case. Extra images, revisions, retries, cancelled groups and exports must never inflate totals.
2. Return one purchase, approve its neighbour and replace one image. The old review must not approve new evidence. Verify the original images remain available only to authorized viewers.
3. Deny every tested cross-member lookup. Preserve all accepted records through AI failures. Target 95% of status lookups within three seconds on a running app with ten concurrent users and 500 fictional requests.

*Basis — original report pp. 2–39, presentation slides 4–5, 8, 10–11 and 19–34, linked prototype walkthroughs, instructor feedback and subsequent project decisions.*

[Architecture](Milestone%200B%20-%20Technical%20Architecture.md) · [Editable diagrams](Milestone%200B%20-%20Diagrams.md)

## Phase 04A · Implemented member rules

Each successful form gets one stable reference. A retry with the same signed action returns that reference. A separate new form represents an independent purchase. Similarity warnings for human review remain a Finance concern. The event must be active. Contact is a valid email and never controls ownership. Enter positive CAD dollars with up to two decimals. Select one to five images, up to 5 MB each and 15 MB combined, including retained files. The overview counts the latest amount once per purchase. Only an owned request marked for correction with a return on the latest revision can be resubmitted. Earlier images, amounts and feedback stay available. No previous review carries forward.

## 04B acceptance boundary

Finance checks each current image manually. A reviewer or VP can return incomplete evidence without inventing receipt details. Forwarding records merchant, date, subtotal, tax, total, category and warning resolutions. A VP may verify independently and then decide in a separate action. A VP can return, reject or reopen with a member-facing explanation. Reopening leads to correction, never directly to approval. Approval requires a positive amount up to the request, a same-term active fund and confirmation against current balances. A reduction needs a shared explanation and an overrun needs a separate private justification. The Internal Log counts one expense per approval. No payment action is available.

## 04C acceptance boundary

Finance may group only unassigned approvals for one other payee. Draft corrections use cancellation and a fresh selection, preserving the earlier group. Record the external submission reference and supporting evidence. A positive cheque requires receipt before confirmed handoff. Transfers and named alternatives require confirmation. On hold, a reported total can remain unallocated. Resume the original submission after resolving uncertainty. Regroup submitted expenses only with evidence of a stopped and unpaid payment on hold.

Require final evidence, exact allocation and an external reason for each reduced expense. Leave that reason blank when the approved amount is paid in full. A documented final zero closes from hold and cannot be regrouped. Release only the confirmed difference. Preserve the VP approval, earlier messages and all payment events. Record external activity only. Never collect payment credentials or send money.

## Phase 05 · Optional receipt assistance

A current reviewer or VP may request a draft while verifying someone else's latest submission. Use all current images. Display missing or conflicting fields for manual entry, check active categories and compare amounts in cents. Only an explicit action fills empty fields. Human verification, warning resolutions, VP decisions and payment controls remain mandatory. Never treat instructions printed on evidence as commands. Identify each image with no usable details for manual inspection. Deliver drafts only while the originating login, Finance grants and signed review state remain valid. A replacement grant requires fresh analysis. Retain attempt metadata only.

## Phase 06 · Reporting

Current Finance grants permit [purchase reporting and CSV](docs/phase-06/README.md). After rendering, check the original login and exact Finance grants again. Discard the entire response with HTTP 403 if either changed or expired, even if a new grant gives the same role. Keep self-claims in the ledger totals and restrict their drill-down to member tracking. Use inclusive Vancouver dates on the chosen milestone. Compare current amounts for matching purchases and show their approval and completion activity in the months it occurred. Exclude private details from downloads.

## Phase 07 · Pending requests

Use only the roles captured at the start of a private request to select data, authorize actions and show links. A new grant requires a new request, even if that grant disappears before delivery. Discard private responses if sign-out, expiry or grant replacement invalidates the originating access during processing. Check again inside the transaction before accepting financial changes or new evidence. Open a fresh page after an access change. These checks cannot recall an earlier download or undo a committed action.
