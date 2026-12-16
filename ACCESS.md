# Milestone 2B · Local identity and evidence

**Phase 02 closed.** Independent QA and Project HQ approved PR #3, merged at `6fcea2b`. Earlier resume notes below are historical. See [Phase 03](INTERFACE.md) for current screens, verified access and pending review.

## Checkpoint and decisions

Independent QA approved 9ab0c4c after 35 tests and confirmation of the signed balance, single closure and sequence corrections. Project HQ approved the merge. On 14 December 2026 the exact head was marked ready and [PR #2](https://github.com/Benhur-007/reimbursement-system/pull/2) merged as 93d937a. Local main matched that tree and passed all 35 tests. Milestone 2A closed. Practice remains at 2eccaba.

The BUS 362 report (pp. 6, 10, 21–27), presentation (member and Finance walkthroughs), instructor feedback and [0A rules](Milestone%200A%20-%20Requirements%20Assessment.md) inform this scope. Local Django accounts replace institutional identity for this project. Check ownership by authenticated ID, never by a supplied email. Retain the instructor corrections on internal reporting, requisitions, budgets and funds. No new financial writes.

- Use Django authentication and server-side sessions, password validation, a local operator command for account creation and a one-time first administrator. Limit login attempts. Keep grant changes serialized and audited. Keep staff flags independent of Finance.
- Use Pillow as the only added runtime dependency to decode, bound and re-encode JPEG and PNG files without metadata. MIME and filenames alone cannot verify pixels. Use five images, 5 MB per image and 15 MB combined, with an 8,192 pixel side and 16 megapixel cap. Store random keys in private local storage outside static routes. Extend receipt references for owner-only staging before a future submission. Keep submitted evidence immutable.
- Keep PostgreSQL socket-only. Narrowly expand permissions for login timestamps, controlled role changes and new evidence references. No infrastructure or paid services.

## Resume

Branch `codex/2b-access` starts at 93d937a. Implementation verified locally and awaiting independent review. No known unfinished code changes. Start with `git status -sb`, `git log -5 --oneline`, `scripts/postgres status` and `.venv/bin/python manage.py showmigrations`. Keep this branch unmerged. Review ledger 0011, the restricted login, receipt contrast and throttle interleavings first. Migrations 0009 and 0010 remain unchanged.

## Set up on the configured Mac

For a new checkout, follow the [foundation tool setup](Milestone%200C.3%20-%20Foundation.md) and [database initialization](DATABASE.md#local-setup-and-interruption-recovery). For an existing 2A or earlier 2B checkout, repeat init once before migrating. It adds the restricted rehash login and preserves existing records and keys. Use start for routine subsequent starts.

```zsh
export UV_PYTHON_INSTALL_DIR="$PWD/.local/python" UV_CACHE_DIR="$PWD/.local/cache"
.local/bootstrap/bin/uv sync --locked --managed-python
scripts/postgres init
.venv/bin/python manage.py migrate
scripts/check
scripts/check-bootstrap
```

The local operator provisions fictional members after checking membership. This avoids public registration or claiming another person's email. The command prompts twice for a password and uses Django's validators and hashing. Never put a password in the command or commit local keys. Run the first line below only on a database with no administrator grant history. It creates an inactive, passwordless operator identity for the initial audit entry. All later grants require the role page.

```zsh
.venv/bin/python manage.py provision cedar Cedar Vale cedar@example.test --first-admin
.venv/bin/python manage.py provision iris Iris Fern iris@example.test
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

Open [Sign in](http://127.0.0.1:8000/login/) with the local username. The member account page links to private receipts and shows role management only for administrators. Sign out by POST. [Django authentication](https://docs.djangoproject.com/en/5.2/topics/auth/default/) rotates the session at login and clears it on logout. The server uses one-hour database sessions and browser-session cookies with HttpOnly and SameSite Lax. Login allows five attempts per normalized username bucket and thirty per source address over five minutes. Success clears the username attempts through that login, preserving later reservations. These counters live in a single local process and reset on restart.

| Current authority | Permitted scope |
|---|---|
| Active member | Stage, list and download own private files. Read evidence on own purchases across revisions. |
| Finance reviewer | Also read submitted evidence for other members. No access to another member's staged files. |
| Finance VP | Same evidence scope. A separate decision authority check exists for future use. |
| Administrator | Grant or revoke roles for active accounts through the audited page. No implicit Finance or VP authority. |
| Django staff or superuser flags | No additional authority in these application routes. |

Role access is additive. Account holders cannot promote themselves. Finance actors can view their own evidence as members but cannot review or decide their own claims. The permission predicates in [accounts/access.py](accounts/access.py) are prerequisites for future services. No review, approval or payment action is available.

### Identity checkpoint · ledger 0009

17 account and catalog checks passed, including two simultaneous administrator removals and real app and reader privilege probes. Migration applied. The existing app login can update only last_login on accounts. A fixed PostgreSQL function serializes grant changes, checks a current active administrator and commits the audit entry with the change. The trusted server supplies the actor from the session. Database credentials must remain private. Expiry is recorded at grant time and evaluated on access. Temporary administrators cannot replace the last permanent administrator. The password upgrade exception is described below.

### Evidence checkpoint · ledger 0010

ReceiptFile now identifies either the staging member or the purchase. A new stage is accessible only to its uploader. The app login can insert four staging columns but cannot choose a request ID, attach an image, change old references or delete history. Submitted files require a matching image and revision in the same purchase. Prior versions remain readable to the owner and active Finance reviewers or VPs. A download checks SHA-256 before returning an attachment with a fixed filename. A missing file, changed bytes or absent legacy digest fails closed. Existing records are not backfilled with invented keys or content.

AccessLog can identify a successful file read. Denials omit both identifiers. No path, receipt content or private key is stored in application logs. Validate all images before saving. Write under `.local/receipts` with exclusive creation, a private directory and owner-only files. No public media route exists. Pillow 13.0.0 is locked in uv.lock. The server rejects mismatches between decoded type, extension and declared MIME type, animation, oversized input or output and invalid dimensions. It applies orientation, strips metadata and retains only re-encoded pixels. The original upload is discarded. JPEG re-encoding is lossy. Use fictional data only.

The database and filesystem cannot share a transaction. If a write fails, roll back the entire batch. Remove only files created by that attempt after confirming no database reference exists. If a commit is ambiguous, a crash occurs or cleanup fails, preserve the files. Inspect local storage against all receipt keys using the trusted operator account before any cleanup. Avoid retrying blindly. No automatic orphan collector or upload deduplication yet.

The first browser run reached the administrator grant but its database assertion ran inside Playwright's event loop. Moved that assertion outside Playwright. The restricted runtime login separately passed staging, linked access, denial and live revocation on disposable PostgreSQL. All 57 tests and both verification scripts passed on rerun.

## Original verification and remaining risks

- Ruff, Django checks, migration consistency, dependency lock and package compatibility passed. The full 57-test run includes the original 35 regression tests, PostgreSQL permission and race checks, Chrome sign-in, download, logout, administrator actions and the status page at phone and desktop widths. Fresh bootstrap, simulated legacy grants, restart and missing-key recovery passed.
- On a disposable database, an additional manual check used the actual restricted app credentials. A staged image remained inaccessible to an administrator and a reviewer. An existing linked image was readable after a Finance grant and denied in the same session on the first request after revocation. The owner retained access. Eight attempts were logged. No development accounts, test database or network listener remained.
- The 17 ledger tables and 32 single-column relationships match the edited ERDs. The two composite foreign keys remain. Empty disposable migration reversal and reapplication passed, as did direct SQL rejection of the mismatched settlement and acceptance of the corrected total.
- Local HTTP only. Do not expose this development server. No production TLS, distributed throttle, identity verification service, password recovery interface, antivirus, deployment checks or populated restore exercise. The Mac operator and database owner are trusted. Expiry takes effect at the next authorization check. There is no background expiry event. Avoid changing accounts or privileges using direct SQL.
- [Upload controls](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) use [Pillow decoding](https://pillow.readthedocs.io/en/stable/reference/Image.html) and bounded, private storage. User quotas, retention, crash recovery tooling, deletion and real submissions remain future work. Never use real receipts. No public download path is configured.
- Before enabling submissions, revalidate ownership, count and aggregate size across selected stages, implement atomic request attachment and retry handling, and preserve history. Before Finance writes, recheck permissions, serialize corrections and approvals, lock shared budgets and funds, revalidate balances, prevent self-action through groups and preserve all settlement and audit guarantees. No new AI, integration or payment service.

## Independent QA follow-up · 2db414d

The original 57 tests passed. QA found grayscale clipping, inconsistent username normalization, counter races and an outdated-hash write failure. Changes preserve grayscale samples, serialize process-local throttle updates and use a separate local database credential for verified hash upgrades. The web and reader logins must retain their current table permissions. No new package or service. Targeted independent review is pending.

**Receipt correction.** A four-shade 16-bit grayscale PNG downloaded as solid white at the reviewed head. Keep native 16-bit samples on re-encoding. Reject 16-bit grayscale with a transparency key rather than silently losing that information. All 12 evidence tests passed, including exact pixel and metadata checks after download. Existing immutable files were untouched. Clipped data cannot be recovered from an already processed file.

**Throttle correction.** The reviewed head allowed the sixth attempt using full-width letters and raised an exception when the cache entry expired just before increment. Use Django's authentication field conversion, then retain the conservative case-folded bucket. One process lock protects admission, fixed-window expiry and successful reset. Each success clears only the attempts up to its own reservation. Later attempts and replacement windows survive. Password verification runs outside the lock. Fourteen login and access checks passed.

**Password upgrades · ledger 0011.** The restricted login reproduced a permission error with an older PBKDF2 hash. Django verifies the password and determines whether an upgrade is due. Only an active account with a valid, outdated hash uses a separate short-lived socket connection as foundation_rehash. The ordinary app login keeps its original last-login column grant. Neither it nor the inspection login can call the upgrade function. The new credential has no direct application table access and cannot grant roles.

The function accepts the account ID, exact old hash and proposed Django PBKDF2-SHA256 hash. It never receives a plaintext password. It checks format and work factor, blocks inactive accounts and updates only if the original hash still matches. The trusted application is responsible for verifying the password. Protect the separate ignored key alongside the other credentials. If the upgrade fails or another password change wins, sign-in fails closed. A simultaneous successful upgrade may require one retry. No account, session or payment rows are rewritten by the migration.

**Before changing Django or password hashers**, check the accepted replacement format, salt length and iteration policy against the new preferred hasher. Keep required legacy verifiers available. Rerun restricted sign-in and concurrent-change tests before adopting the change. See [Django password upgrading](https://docs.djangoproject.com/en/5.2/topics/auth/passwords/#password-upgrading).

**Resume at targeted independent QA.** All 66 tests passed, including the prior 57, both Chrome journeys and nine new regression tests. Both verification scripts, Ruff, Django checks and migration consistency passed. The restricted app login upgraded a fictional 600,000-iteration hash and retained a working session. Wrong passwords, stale values, weak replacements and inactive accounts did not trigger a successful rewrite. The fresh cluster and upgraded database passed all three privilege checks. Manual disposable checks repeated private downloads, live revocation, migration rollback and reapplication, and mismatched and balanced settlements. No known unfinished code changes. Keep PR #3 unmerged and all deferred financial controls in force.

## Phase 04A · Member access

The [member walkthrough](PHASE04A.md) supersedes the 2B submission limitations above. Ownership comes from the active session. Member dashboard, carry-forward, detail and correction URLs use the same owner boundary for members, administrators and Finance. The existing submitted-evidence download policy remains in force. Being able to read another member’s submitted image never allows attaching it to a purchase. Private stages still require the uploader.

The signed form binds owner, request or new action, expected revision and a random UUID. CSRF protection still applies. A consumed ticket leads back to its saved reference and cannot change the result. A stale correction gets 409. Direct foreign lookups get 404 and an access record without identifiers. Details log successful access. Review queries select shared feedback separately from private fields. The application login has only the new function execution grant described in [database notes](DATABASE.md). The offline practice catalog uses the owner login and the initial disabled operator identity. No Finance action is enabled.

For submitted images, the [revision download](ledger/views.py) resolves an image link through the same visibility check as the original file route. It rechecks private bytes and records access. The filename and accessible label use request reference, revision number and image position. A retained file can have a different position in a later revision. File identifiers remain internal selection values and never grant access. Private uploads are numbered in the current uploader’s list until attached.

## Phase 04B · Finance access

The [Finance workflow](PHASE04B.md) replaces the remaining 04A review restrictions. An active Finance reviewer or VP sees submitted evidence through the same authorized attachment route. View image loads those bytes on demand. Verification and approval also recheck stored digests. A bad image can still be returned. The queue and review endpoint exclude the actor’s own requests. Their own Internal Log links lead to member tracking. Admin, staff flags and expired grants confer no Finance access.

VP decisions and catalog writes need a current VP grant. Signed forms expire after one hour and bind the actor to the record shown. Only the shared explanation appears in member history. Notes, warning resolutions and overrun justifications stay in Finance. Review access, approvals, returns, rejection, reopening and catalog changes leave history. No external payment authority has been enabled.

## Phase 04C · Recording external payments

Payments and payment details require current Finance or VP authority. Self-owned groups are excluded. The authenticated actor, signed payee selection or event version, and CSRF checks protect HTTP writes. Role revocation and expiry are checked again in PostgreSQL. Member tracking uses the owner's unreleased item only. It displays the payment stage and final shared reduction explanation. Private case references, internal reasons and other members' details stay out of tracking. Use fictional references only. Never paste banking information or credentials into free text.
