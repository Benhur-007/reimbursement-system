# Finance review and approval

[Representative screenshots](docs/phase-04b/README.md) · [Database controls](DATABASE.md#phase-04b--ledger-0013) · [Editable diagrams](Milestone%200B%20-%20Diagrams.md) · [Permissions](ACCESS.md#phase-04b--finance-access)

## Resume and review

Work on codex/phase-04b from main 31b6cc4, the verified merge of PR #5. Commit 2ad1b07 closes 04A and corrects multiline search. da5351f adds the restricted routines and initial race tests. 1312fe8 connects the screens, member tracking, browser checks and HTTP regressions. Independent QA and owner approval are pending. Leave the branch unmerged and payment writes disabled.

Start with git status -sb and git log -5 --oneline. Follow [local setup](README.md#run-on-the-configured-mac), including migration 0013. Use fictional accounts only. An administrator grants Finance reviewer and VP roles to other accounts. No extra service, package or credentials are needed.

## Walkthrough

1. As VP, open Budgets & funding. Create a source, event in the same term and category. Existing names and terms remain fixed for history. Edit allocations, default funding and active status with a reason.
2. Submit a purchase as a different member. Open Review queue as a reviewer. Inspect each image. Return for correction with the image number and an explanation. The member can replace that image under the same request reference.
3. Verify the latest revision. Compare total against request and subtotal plus tax. The same amount for the same member and event, or a matching submitted image digest across purchases, prompts human review. A rule match discloses no other request identifier. Explain any discrepancy before forwarding. The VP can also perform this verification as a separate step.
4. Filter by VP decision. Check the review, image version, resolutions and funding. Approve up to the request, return for correction or reject. A reduction needs a member message. An overrun also needs a private justification. If another decision changes a balance, inspect the updated figures before confirming again. A new similarity warning needs resolution.
5. Follow the Internal Log link to see the decision and original balances. Member tracking shows the shared reason, requested amount, approval and pending payment. For a rejection, use the Rejected filter to reopen with a reason. The member must correct and Finance must verify again.

## Evidence and limits

- scripts/check passed Ruff, format, Django, migration and privilege checks and all 100 tests on disposable PostgreSQL. scripts/check-bootstrap passed fresh installation, reversal, reapplication, legacy grant detection and restart recovery, including the intentional missing-key refusal.
- [Workflow tests](ledger/test_workflow.py) cover simultaneous decisions, shared events and sources, stale forms, corrections, damaged evidence, warnings, role changes, duplicate attempts, rollback and private explanations. [Chrome](ledger/test_finance_browser.py) exercised a reviewer and VP on separate sessions, keyboard receipt inspection, an overrun error, approval on mobile and the member outcome. Layout checks cover 320, 390, 900, 1100 and 1366 pixels with 100%, 125%, 150% and 200% text. Light and dark captures were reviewed at phone and desktop widths.
- A separate exercise using two signed-in Django clients and the restricted app login submitted $37.10 with two images. A change from $29 to $30 available invalidated an old VP confirmation without a decision. A fresh $33.20 approval recorded the $30 snapshot and a private justification. Replay returned 409. One expense remained. The member saw only the shared explanation.
- Regenerate only the Finance captures with MEMBER_SCREENSHOTS=1 .venv/bin/python manage.py test ledger.test_finance_browser. Files appear under ignored .local/04a and its dark subdirectory with the b- prefix. The gallery selects one theme per size.
- QA should repeat cross-event funding contention, expiry during review, damaged image returns and private note isolation. The similarity rules can miss related purchases and flag legitimate ones. There is no automated extraction, notification delivery, payment grouping, settlement or export. Screens are sized for a local club demonstration without pagination. Physical phones, other browser engines, screen readers, production load and deployment remain unverified.

## Closed

Independent QA and Project HQ approved 6b130e7 with 100 passing tests and no blockers. PR #6 merged at 0071bcd. The synchronized main tree matched the approved commit and passed all 100 tests. The device and deployment limitations above remain. The first 04C checkpoint addresses receipt focus and cumulative balance limits.
