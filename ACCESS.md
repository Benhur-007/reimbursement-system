# Milestone 2B · Local identity and evidence

## Checkpoint and proposed changes

Independent QA approved 9ab0c4c after 35 tests and confirmation of the signed balance, single closure and sequence corrections. Project HQ approved the merge. On 14 December 2026 the exact head was marked ready and [PR #2](https://github.com/Benhur-007/reimbursement-system/pull/2) merged as 93d937a. Local main matched that tree and passed all 35 tests. Milestone 2A closed. Practice remains at 2eccaba.

The BUS 362 report (pp. 6, 10, 21–27), presentation (member and Finance walkthroughs), instructor feedback and [0A rules](Milestone%200A%20-%20Requirements%20Assessment.md) inform this scope. Local Django accounts replace institutional identity for this project. Check ownership by authenticated ID, never by a supplied email. Retain the instructor corrections on internal reporting, requisitions, budgets and funds. No new financial writes.

- Use Django authentication and server-side sessions, password validation, a local operator command for account creation and a one-time first administrator. Limit login attempts. Keep grant changes serialized and audited. Keep staff flags independent of Finance.
- Add Pillow as the sole proposed runtime dependency to decode, bound and re-encode JPEG and PNG files without metadata. MIME and filenames alone cannot verify pixels. Use five images, 5 MB per image and 15 MB combined, with an 8,192 pixel side and 16 megapixel cap. Store random keys in private local storage outside static routes. Extend receipt references for owner-only staging before a future submission. Keep submitted evidence immutable.
- Keep PostgreSQL socket-only. Narrowly expand permissions for login timestamps, controlled role changes and new evidence references. No infrastructure or paid services.

## Resume

Branch `codex/2b-access` starts at 93d937a. Next implement and test accounts, grants, private uploads, retrieval and failure cleanup. Check Git status, migrations and this record before resuming. Run both verification scripts and seek independent review before merging.

### Identity checkpoint · ledger 0009

17 account and catalog checks passed, including two simultaneous administrator removals and real app and reader privilege probes. Migration applied. The existing app login can update only last_login on accounts. A fixed PostgreSQL function serializes grant changes, checks a current active administrator and commits the audit entry with the change. The trusted server supplies the actor from the session. Database credentials must remain private. Expiry is recorded at grant time and evaluated on access. Temporary administrators cannot replace the last permanent administrator. Next verify storage and browser paths.
