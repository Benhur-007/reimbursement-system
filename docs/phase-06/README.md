# Finance reports

[Desktop](desktop.png) · [Phone in dark mode](phone.png) · [Calculation and export code](../../ledger/reports.py)

Open **Finance → Reports** as a reviewer or VP. Choose submission, approval or payment completion and inclusive Vancouver dates. Approval and completion require that milestone even without date limits. Apply filters before downloading. Each download reads current records across all matching pages. Changes since the screen loaded can affect the file.

The Internal Log already lists approvals. Payments tracks groups and cancelled history. Budgets & funding shows current balances across all purchases. Reports adds comparisons across stages, a monthly table, and a CSV. The monthly table follows the selected purchases through every active month. For example, select November approvals to see which were settled in December. Select December completions to measure December reimbursements.

## Reconcile a purchase

- Count the approved revision or, before approval, the latest submission. Include rejected requests in requested totals only. Internal reductions compare the approved purchases with their requested amounts.
- An open approval reserves its full value even during a hold or after cancellation. Only a closed allocation supplies an actual. A final zero closes the reservation. Blank CSV cells and dashes in purchase rows mean missing values. Summary figures sum known amounts.
- Approved equals reserved plus reimbursed plus external reductions. Available equals allocation minus reserved minus reimbursed for both the event and the charged fund. Use all dates and statuses when checking overall balances.
- Own purchases count toward totals. Follow their member links for details. Another authorized person must manage them. CSV omits identity, contact, merchant, purpose, reasons, notes and evidence. Formula-like catalog text receives a leading apostrophe. Treat downloaded copies as private.

## Try it

Use the [payment exercise](../../PHASE04C.md) on an isolated fictional event. Export while on hold and again after settlement. Count distinct request references and sum the CAD columns by fund. Expect two purchases, $140 requested and $130 approved in both files. The second shows $125 reimbursed, $10 reduced internally, $5 reduced externally and nothing reserved. Check that available funds rose by $5. Repeat with $41.60 and $212.48 paid in full. Both reductions should be zero.

The screenshots include an extra $41.60 awaiting grouping. Use **Approved but unpaid** to isolate it. To reproduce the captures run `MEMBER_SCREENSHOTS=1 .venv/bin/python manage.py test ledger.test_report_browser`. The shared journey writes to ignored `.local/04a/`. The screen paginates 25 purchases at a time. Filtering scans the ledger and results are buffered in memory. Tests cover 500 matching purchases. Larger deployments would need profiling.
