# Payments and reconciliation

[Gallery](docs/phase-04c/README.md) · [Database](DATABASE.md#phase-04c) · [Exercise](LEARNING.md#phase-04c--when-does-a-reservation-change)

## Independent QA

Branch codex/phase-04c starts at verified main 0071bcd. Checkpoint ff6e433 resolves the 04B findings. Checkpoint 0bc172e adds record_payment and database tests. The remaining changes connect the payment workspace, member tracking, regression tests and documentation. Independent QA and Project HQ approval are pending. Keep this branch unmerged and Phase 05 out of scope.

## Local walkthrough

Follow the README setup through migration 0015. Use only fictional accounts, receipts and evidence references. Sign in as a Finance reviewer or VP other than the payee. Open Payments from the navigation or Internal Log. Group eligible expenses under one payee, choose the method and save a draft. Change the selection or method by cancelling the draft and creating another. Record the existing external submission reference and supporting evidence.

For a cheque, record receipt and then handoff. For transfers and named alternatives, record the external confirmation. If there is a delay or the split is uncertain, place the group on hold. An optional reported amount does not settle anything. Resume the existing submission once resolved. A stopped, unpaid submission requires a hold, explanation, explicit confirmation and evidence before regrouping. A documented final refusal instead closes the held group with zero allocated to every expense. Closed items cannot be regrouped.

Enter each actual amount, even zero. Explain each shortfall separately from any internal reduction. The amounts must match the confirmed total exactly. Check the Internal Log, member tracking and available balances after recording the outcome. No money moves through the application.

## Verification

- scripts/check passed all 111 tests, Ruff, Django, migration consistency and permission checks. scripts/check-bootstrap passed isolated recovery and privilege checks including intentional refusal with a missing key.
- Separate restricted Django sessions exercised submission through final payment. The $140 requested and $130 approved cheque rejected $124 against $85 plus $40, then closed at $125. The transfer paid $41.60 plus $212.48 in full. The $500 event ended with $379.08 spent, nothing reserved and $120.92 available.
- Automated coverage includes authority, mixed payees, repeated writes, cancellation, hold, zero, incorrect allocations, rollback, concurrent grouping and closure, approval and budget races, cumulative range checks and keyboard focus on both successful and failed receipt loads.
- The Chrome journey covers five widths from 320 to 1366 px and 100%, 125%, 150% and 200% text. Desktop and mobile screenshots were inspected in light and dark themes. Regenerate with MEMBER_SCREENSHOTS=1 .venv/bin/python manage.py test ledger.test_payment_browser. Local captures use the c- prefix in .local/04a.
- Independent QA should repeat concurrent and stale operations, check evidence privacy and verify that held totals never count as actuals. Evidence references rely on human verification. No banking credentials, payment integrations, AI or exports are required. Physical devices, other browser engines, assistive technology, production scale and deployment remain unverified.
