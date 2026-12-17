# Phase 07 verification · 16 December 2026

Local Codex checks on the configured Mac, starting from `e05c4ee`. Independent final QA and owner practice are pending.

## What passed

- Installed the locked dependencies into a new virtual environment using cached uv 0.13.15 and managed Python 3.14.11. `uv pip check` passed. Used installed PostgreSQL 17.12 and Chrome. Fresh downloads and a second Mac were outside this check.
- `scripts/check` passed once at the final code checkpoint. Ruff, formatting, Django configuration, migration consistency, three restricted identities and **149 tests** passed in the disposable PostgreSQL run. This includes Playwright journeys, simulated OCR failures, self-claim and cross-member denials, replay, shared funds, concurrent grouping and settlement, failed commits and stale forms.
- [New regressions](../../ledger/test_delivery.py) block replacement grants during receipt reads, expiry during the final grant query and review writes after logout or grant replacement while waiting for a request lock. Sign-out clears open review images and suggestions in Chrome. Existing downloads and previously rendered pages cannot be recalled.
- `scripts/demo check` exercised signed forms as the restricted web login. A corrected purchase retained its first image. A cancelled draft, hold and failed $124 split left $130 reserved. $85 + $40 closed at $125. Rejection, final refusal, delayed payment and pending review remained distinct in CSV. The [demo script](../../scripts/portfolio.py) checks both balances, decision counts and member privacy.
- In a separate interactive Chrome check, resuming P-4 and entering $24 against $23 left $25 reserved. Correcting to $23 yielded $148 spent, $352 event availability and $852 fund availability. A browser regression now checks focus, retained entries and renewed confirmation.
- After a reset, three isolated Chrome profiles completed the $41.60 Welcome cards exercise through submission, review, VP approval, grouping and final transfer recording. The member saw Paid in full. The seventh CSV purchase showed $41.60 reimbursed. Both demo runs ended and their directories were removed.
- Chrome accessibility tree and DOM checks sampled 13 page and role combinations at 390 px dark and 1366 px light with 150% root text. No unnamed links, buttons, text fields, selects, checkboxes or disclosure controls detected. No duplicate IDs, missing description targets or horizontal page overflow detected. Existing journeys cover keyboard, reduced motion, disabled scripting and layouts down to 320 px and up to 200% text. No VoiceOver, physical phone, other browser engine, formal contrast audit or human usability study.

## Recovery and deployment limits

`scripts/check-bootstrap` passed interrupted initialization, restart with sentinel data, migration recovery and missing-key refusal. With writers stopped, [scripts/demo check](../../scripts/demo) paired a [PostgreSQL dump](https://www.postgresql.org/docs/17/backup-dump.html) with the receipt directory, stopped the source and restored both into a fresh cluster with new keys. All table fingerprints, sequence values, balances, filenames and eight image digests matched. Fresh sessions could open reports and download original evidence as owner. An administrator alone received 404. The drill retains no backup. It does not test off-site retention, disaster recovery time or recovery of active sessions.

`manage.py check --deploy` flagged four local HTTP settings, HSTS, HTTPS redirect and secure session and CSRF cookies. Debug is off and hosts are local. Before any hosting decision, review the [Django checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/), TLS, production server, secret isolation, shared login throttling, monitoring and encrypted backup retention. A simultaneous administrator change can conservatively deny a write. Check current records before retrying. No public deployment.

## Local performance sample

One loopback run after the initial delivery fix, before the final expiry and confirmation refinements. Django development server, 500 fictional requests, 204 approvals, 10 distinct member sessions starting together, 15 status reads each. Median **225 ms**, p95 **370 ms**, maximum **402 ms**. All 150 met the three-second target. These are HTTP timings without page painting.

Ten sequential reads per route gave median times of 49 ms for member overview, 95 ms for the queue, 62 ms for review, 109 ms for payments, 34 ms for payment detail, 51 ms for reports and 58 ms for CSV including parsing all 500 rows. The queue and payment lists render all matching records. Reports scan the ledger and buffer results. Profile those paths first if volume grows. No sustained load or production capacity estimate.

## PR #10 · Temporary grants

At `3843679`, [14 cases](../../ledger/test_delivery.py) exposed receipt bytes, listings, the administrator directory or privileged navigation when a grant appeared after capture and vanished before validation. The corrected views limit queries and navigation to the starting roles. Tests use real grants and revocations with a simulated clock for expiry. A separate two-connection check kept the new grant active. The paused download returned 404, a fresh request returned 200 and revocation restored 404.

After correction, 54 focused tests and the single full `scripts/check` run of 152 tests passed. Both `scripts/check-bootstrap` and `scripts/demo check` passed. Independent targeted re-verification remains pending.
