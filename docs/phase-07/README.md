# Reimburse · Local portfolio demonstration

A member asks why a $100 purchase paid out at $85. Finance needs the original evidence, the VP’s decision and the external payer’s explanation. Reimburse keeps those answers on one purchase even after a correction or a cancelled payment. This independent learning project uses fictional club records. It never moves money.

![Member overview showing six purchases by status](overview.png)

Python and Django handle forms, sessions and permissions. Templates, CSS and small JavaScript enhancements provide the interface. PostgreSQL stores integer CAD cents, preserves audit history and locks shared balances. The [transaction diagram](../../Milestone%200B%20-%20Diagrams.md#7-pending-private-requests) explains checks after waits. Private images stay outside the web assets. An administrator grants roles. A different person must handle a Finance user’s own claim.

Optional Apple Vision OCR and local rules suggest six fields. The [Phase 05 evaluation](../../PHASE05.md) matched 34 of 36 values on six clean synthetic examples, including one correctly missing value. Split taxes and indirect category wording caused omissions. Real photos and time savings remain unmeasured. The demo runs manually with OCR off.

## Owner walkthrough · operate the Mac yourself

From this Git checkout on the configured Mac, run `scripts/demo` in Terminal. A new checkout needs the [foundation tools](../../Milestone%200C.3%20-%20Foundation.md#reproduce-on-a-fresh-mac-checkout) through locked dependency sync and PostgreSQL 17 binaries. The launcher creates its own database, keys and evidence folder. Choose a unique throwaway password of 12 or more characters for this run. Keep it off camera. Wait for startup and open [local sign-in](http://127.0.0.1:8070/login/). Switch through **Account settings → Sign out** or use separate browser profiles.

1. **fern · member** — Open Paper lantern kits. Compare the $110 original with the corrected $100, $90 approval and $85 final amount. Read the two reasons aloud. On Overview the status totals use requested dollars.
2. **rowan · reviewer** — In Payments compare cancelled P-1 and reconciled P-2. Only P-2 pays the $85 kits and $40 posters. In Reports download CSV privately. Find six unique references. R-3 was rejected, R-4 closed at zero, R-5 is on hold with a blank actual and R-6 awaits review. Check $167 approved = $125 reimbursed + $25 reserved + $17 external reductions.
3. **Try a failed save** — Resume P-4 with fictional evidence `Case 103 corrected`. Try $24 total and $23 for E-4, explain the $2 shipping exclusion, enter `Case 103 receipt` and confirm. Expect a [focused error](allocation.png). Check the $25 reservation, then correct the total to $23 and confirm again. Budgets & funding should show $352 available for the event and $852 for the fund.
4. **Finish a new purchase** — As fern, start a new purchase for Lantern workshop, purpose Welcome cards, $41.60. Select private upload 1 and submit. As rowan open it in Review queue, inspect the image and verify North Print, 12 November 2026, Printing, $40 subtotal and $1.60 tax. As **sage · VP** approve $41.60 from Club activities. As rowan group the expense in Payments, choose E-transfer, record reference `ET-104` with evidence `Filing 104` and confirm $41.60 for both amounts using `Confirmation 104`. Leave the reduction reason blank. Check fern’s status and the CSV again.

**Reset** with Control-C in Terminal, close demo tabs and rerun `scripts/demo`. The launcher stops and removes only its temporary installation. Downloads remain on the Mac. After a forced termination, use the printed temporary path to inspect any leftover cluster before cleanup. Never clear the project’s `.local` folder to reset.

**Personal responsibility** — Codex assisted with implementation and checks. The owner’s practice is to operate the demo, trace one decision through the code, explain the controls and record firsthand findings in [Learning](../../LEARNING.md). Personal testing and independent final QA remain open. See [verification and limits](verification.md).
