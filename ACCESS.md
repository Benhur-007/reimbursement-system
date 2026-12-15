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

### Evidence checkpoint · ledger 0010

ReceiptFile now identifies either the staging member or the purchase. A new stage is accessible only to its uploader. The app login can insert four staging columns but cannot choose a request ID, attach an image, change old references or delete history. Submitted files require a matching image and revision in the same purchase. Prior versions remain readable to the owner and active Finance reviewers or VPs. A download checks SHA-256 before returning an attachment with a fixed filename. A missing file, changed bytes or absent legacy digest fails closed. Existing records are not backfilled with invented keys or content.

AccessLog can identify a successful file read. Denials omit both identifiers. No path, receipt content or private key is stored in application logs. Validate all images before saving. Write under `.local/receipts` with exclusive creation, a private directory and owner-only files. No public media route exists. Pillow 13.0.0 is locked in uv.lock. The server rejects mismatches between decoded type, extension and declared MIME type, animation, oversized input or output and invalid dimensions. It applies orientation, strips metadata and retains only re-encoded pixels. The original upload is discarded. JPEG re-encoding is lossy. Use fictional data only.

The database and filesystem cannot share a transaction. If a write fails, roll back the entire batch. Remove only files created by that attempt after confirming no database reference exists. If a commit is ambiguous, a crash occurs or cleanup fails, preserve the files. Inspect local storage against all receipt keys using the trusted operator account before any cleanup. Avoid retrying blindly. No automatic orphan collector or upload deduplication yet.

The first browser run reached the administrator grant but its database assertion ran inside Playwright's event loop. Moved that assertion outside Playwright. The restricted runtime login separately passed staging, linked access, denial and live revocation on disposable PostgreSQL. All 57 tests and both verification scripts passed on rerun.
