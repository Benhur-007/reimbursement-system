# Milestone 2A · PostgreSQL implementation

Branch `codex/2a-database` starts at b416313. [Foundation review and closure](Milestone%200C.3%20-%20Foundation.md) · [Business rules](Milestone%200A%20-%20Requirements%20Assessment.md) · [Architecture](Milestone%200B%20-%20Technical%20Architecture.md)

## Scope and decisions before migration

- BUS 362 report pp. 4, 21–28, 36 and presentation slides 10–11, 33 plus instructor feedback were checked locally. Keep private sources out of Git. The final 0A/0B rules govern where the prototype differs.
- Include event budgets and funding sources explicitly. Keep the event's default distinct from the fund actually charged. Scope names to a term for recurring events and term-opening fund balances. Use integer CAD cents. Derive balances later.
- Preserve a stable owner and request across corrections. Version the purchase details and ordered evidence together. Later reviews must identify that exact revision. A return allows correction. Rejection needs a VP reopening first.
- Internal records drive reports. Sheets export and report files are deferred. Finance creates a requisition for one payee through a payment group, with a unique cheque number before submission. Keep requested, approved and final paid amounts separate. No workflow, external payments or AI in this change.
- Proposed local changes use existing Django, Psycopg and PostgreSQL only. Harden bootstrap and existing grants, deny runtime writes to schema history, restrict audit records to append and read, and add an inspection login limited to selected fictional data. Keep the private Unix socket. Optional DBeaver and a Unix socket JDBC adapter are separate learning tools. No installations or TCP listener planned.

## Resume · 14 December 2026

**Historical 2A checkpoint.** 0C is closed. 2A has 17 new business tables, nine new migrations including the account constraint, and [editable ERDs](Milestone%200B%20-%20Diagrams.md). No known unfinished schema edits. Check `git status -sb`, `git log -7 --oneline`, `scripts/postgres status` and `.venv/bin/python manage.py showmigrations` before continuing. Inspect local changes before repeating steps. Do not run the original 0C bootstrap on the upgraded database.

- **Verified on the configured Mac.** Ruff, Django configuration and migration checks, 35 tests including desktop and mobile Chrome, plus `scripts/check-bootstrap` passed. All 25 migrations applied. The ERDs match the 17 ledger tables and 30 single-column foreign keys. Two additional composite keys enforce matching terms and owners on existing links. Mermaid rendering was not checked in a GUI.
- **Database verification.** Fresh setup, repeat initialization with sentinel data, missing-key refusal, application and reader permissions, and migration reversal to ledger 0002 and reapplication on empty disposable tables passed. Separate connections racing the same approval, grouping and settlement produced one winner each. The two financial examples reconciled. Direct SQL confirmed that 12,400 cents rolled back with both allocations still unknown, then 12,500 committed against 13,000 approved. The reader queries ran successfully. No development users, requests or test database remained.
- **Outstanding.** Independent review should rerun both check scripts and inspect grants, migrations and deferred constraints. DBeaver and populated backup restoration are untested. Next address role administration, ownership and correction rules before enabling writes. File handling, member pages, financial services, complete audit coverage, performance and reporting remain later work. No AI or paid services introduced.

### Local setup and interruption recovery

On an existing 0C checkout or a new checkout with the [foundation tools](Milestone%200C.3%20-%20Foundation.md), run these in order once before using this branch.

```zsh
scripts/postgres init
.venv/bin/python manage.py migrate
scripts/check
```

Use `scripts/postgres start` for later starts. Run one setup process at a time. The private cluster now has a separate foundation_reader login. New owner tables get no automatic app access. The app can read Django migration history and identity tables and use sessions. Identity administration remains deferred.

If interrupted, check status and the end of `.local/postgres.log` privately. Repeating init preserves existing keys and data, completes missing roles and grants, and leaves abandoned `.local/init.*` scratch directories alone. Repeat migrate to finish pending atomic migrations. Never fake migrations, promote scratch files or delete .local to retry. If an old cluster is incomplete, keys are missing or mismatched, or socket settings differ, stop and preserve the directory. Restore a matching known-good cluster and keys together or reconstruct in a separate fresh checkout after accounting for existing data. No automatic repair of corrupt clusters. Run `scripts/check-bootstrap` for a disposable recovery test.

### Reference records · accounts and ledger 0002

Eight ledger tests passed before applying the reference migrations. Supplied local account emails are case-insensitively unique. The 0C local username still works without email. Verified identity, required names and contact validation belong to onboarding. Grants record the account, grantor, expiry and revocation actor/time. Self-grants and duplicate indefinite open grants fail. The runtime can only read grants. Before enabling writes, design first-admin provisioning, authorized administrator checks, overlap checks for temporary grants, last-admin protection and atomic auditing.

Inactive categories, funds and event budgets remain addressable. A composite foreign key keeps an event’s default fund in the same term. Category names are unique across terms. The ORM rejects fractional cents before integer coercion. PostgreSQL rejects negative limits and balances.

### Purchase evidence and history · ledger 0003

Sixteen ledger tests passed before applying 0003. Each submission UUID is unique per owner across all requests and revisions. The duplicate owner column on a revision is bound to the request by a composite foreign key. On insert, deferred PostgreSQL constraints check revision 1, preceding revision and declared image count at commit. Positive unique image positions cannot exceed the count. A receipt file is a random key scoped to one request. No image bytes are stored or uploaded.

The runtime can read purchase records and only append and read audit and access history. Denied lookups omit request IDs. Schema owners remain trusted. Grants protect history from the app, including bulk SQL changes. These constraints do not authenticate an actor, authorize a transition or sanitize audit payloads. Future writers must allowlist fields, omit keys, contact details and image contents, log actions in the same transaction and return the existing result on retry. Historical changes by the migration owner require separate review.

### Financial records · ledger 0004 and 0005

Twenty-four ledger tests passed before applying 0004–0005. Schema only. No application writes are granted on these tables.

- A review verifies a specific revision, category and amount. Flags and their resolutions belong to that revision. A reviewer can record a return message. A decision references one review uniquely. Inserts reject self-review, self-decision, replaced evidence and superseded reviews. Approval also requires resolved flags, available balance snapshots, and the matching expense at commit. Request and decision each identify at most one expense. Its amount must be positive, within the request, explained if reduced, and justified separately if over either snapshot.
- A group combines expenses for one payee. One unreleased link per expense prevents double grouping. Draft cheques can have no number. A submitted cheque needs a unique reference. Name the method for Other. Stage allocations and the confirmation event before changing group status, within one transaction. The group row lock serializes competing item writes. Closure needs evidence, a received event for a positive cheque, actuals from zero through approved, reasons for reductions and an exact sum. Only cancellation releases items. An uncertain amount stays on hold.
- These PostgreSQL checks guard insertions and group writes. They rely on trusted migration owners and restricted runtime grants. No checks yet for actual administrator or VP authority, the whole status sequence, stopped-payment proof, full event chronology or live budget availability. Before granting any writes, enforce these at the service boundary, including locking across different purchases using a shared budget and fund. Verify changes against stale views and simultaneous corrections. Maintain immutable history and derive balances at settlement. No transfers or AI calls.

### Unreadable evidence · ledger 0006

A return requires a member message and can omit unreadable details. A completed verification still requires a merchant, date, category and positive verified amount. A returned review cannot authorize an expense. Nine financial tests passed before migration. If returns with missing details exist, reversing 0006 to required columns would fail. Preserve the records and use a forward migration.

## Read-only inspection

The local `foundation_reader` login has selected [PostgreSQL table and column grants](https://www.postgresql.org/docs/17/sql-grant.html). It can inspect the catalog, request IDs and statuses, revision amounts, ordered image links, approved expenses and selected payment fields. It cannot read logins, sessions, contact addresses, submission keys, file keys, private notes or history. It cannot write business data even if a client changes the read-only session default.

For optional [DBeaver PostgreSQL setup](https://dbeaver.com/docs/dbeaver/Database-driver-PostgreSQL/), use a dedicated driver configuration. The [pgJDBC Unix socket instructions](https://jdbc.postgresql.org/documentation/use/#unix-sockets) describe the additional junixsocket library. Neither GUI nor adapter is a project dependency or installed by these steps.

1. Start the cluster. Choose database `foundation_dev`, user `foundation_reader`, port 5432 and localhost as the JDBC host placeholder. Supply only the private password from `.local/keys/reader` through the local password prompt. Keep it out of URLs and screenshots.
2. With the optional adapter available, set driver property `socketFactory` to `org.newsclub.net.unix.AFUNIXSocketFactory$FactoryArg`. Set `socketFactoryArg` to the absolute path printed by `printf '%s\n' "$PWD/.local/socket/.s.PGSQL.5432"` from the project root. Enable read-only mode and leave other databases hidden. Do not change PostgreSQL networking or enable a tunnel if the driver fails.
3. Verify the result before inspecting anything. Expect foundation_reader, foundation_dev, NULL, an empty listener string and on. Use the columns listed in [the exercises](LEARNING.md) where full-table browsing is restricted.

```sql
SELECT current_user, current_database(), inet_server_addr(),
       current_setting('listen_addresses'), current_setting('transaction_read_only');
```

The DBeaver GUI connection remains untested. The login and socket can also be checked with the bundled client on the configured Mac.

```zsh
PGPASSWORD="$(cat .local/keys/reader)" .local/Postgres.app/Contents/Versions/17/bin/psql -X \
  -h "$PWD/.local/socket" -p 5432 -U foundation_reader -d foundation_dev
```

### PR #2 · Independent QA corrections

Independent QA passed all 32 tests at d4081ed. The additional tests reproduced silent snapshot coercion and two closure events in one transaction. The upgraded cluster also retained seven sequence grants.

- **0007** keeps both balance snapshots as nullable signed bigints. The ORM accepts integer cents and decimal digit strings with an optional minus sign. It rejects Booleans, floats and fractional values. Existing snapshots are untouched. Previously truncated values cannot be reconstructed automatically.
- A partial unique constraint permits only one closed event per group. Other statuses can repeat. A failed duplicate settlement rolls back its allocations, event and group changes. A disposable 0006 database with duplicate closures refused 0007 and retained both events and the allocation. If this happens, stop and review the original evidence with the owner. Never fake the migration or discard history.
- **0008** removes the seven inherited account, auth and content type sequence grants. Reversing it does not restore excess privileges. No app or inspection login needs direct sequence access. Identity inserts into history still work.

For an already configured 2A checkout run `scripts/postgres start`, `.venv/bin/python manage.py migrate`, `scripts/check` and `scripts/check-bootstrap`. Both scripts passed, including fresh setup, injected legacy grants, upgrade, restart, concurrent writes and financial reconciliation. The manual 12,400-cent mismatch and 12,500-cent settlement were rechecked on disposable PostgreSQL.

**Outstanding after 2A verification.** Before enabling workflows, enforce application-level authorization, serialize corrections against approvals, lock shared budgets and funds across purchases and revalidate current balances before committing. These remain outstanding.

**2A closed.** Independent verification approved all three corrections at 9ab0c4c. Project HQ approved the merge. See [2B status and changes](ACCESS.md) for the current permissions and verification boundary. The earlier review instructions above describe the pre-merge checkpoint.


## 2B database changes

Migrations 0009 and 0010 add the restricted role function, last-login permission, receipt staging metadata and access-log link. 27 migrations now apply. Both the upgrade and a fresh cluster passed the app and reader checks. Refer to the [2B guide](ACCESS.md) for setup. The 2A permission descriptions above apply to the historical schema.

The app can insert only storage key, uploader ID, format and digest on receipt files. It cannot set request_id or edit or delete evidence. The existing image-link trigger requires a matching request, which excludes unattached stages. The reader cannot inspect receipt files or access logs. Future attachment must take place in a separately authorized transaction. Do not reverse 0010 over populated staging records or discard evidence to force a downgrade. Keep backups of the database and private files together.

### 2B QA follow-up · ledger 0011

Run `scripts/postgres init` once before migrating from the original PR #3 head. It creates the separate foundation_rehash credential in the project cluster. Migration 0011 grants only that role execution of the password upgrade function. It adds no tables. The normal application and inspection roles retain their account restrictions. A rollback drops the function and leaves the isolated login without table access. See [access setup and limitations](ACCESS.md). All financial safeguards remain required.

## Phase 04A · ledger 0012

[Migration 0012](ledger/migrations/0012_member_submission.py) adds one security definer function. No table or sequence grant changes. The search path includes the owner-controlled public schema for the existing evidence trigger, after pg_catalog and before pg_temp. Execution is revoked from PUBLIC and granted to foundation_app. The role checks in config/check_database.py cover all three identities. Reversal drops only the function and preserves submissions.

Django authenticates the actor and validates the signed ticket, contact, amount, decoded files, digests and total bytes. The database cannot inspect filesystem bytes. A transaction advisory lock derived from the ticket serializes inline upload retries before writing files. The function locks the active actor, checks the owner key, locks an active event and for corrections locks the owned request. The latest revision must match the form and the latest review must record a return directly or through a VP return decision. An approved expense blocks edits. Evidence rows lock in ID order. A matching count excludes duplicates and foreign files.

Only previously staged rows change ownership scope. Existing files never change. The request returns to submitted, with a new numbered revision, ordered links and one audit entry. The audit targets the immutable revision and stores status, revision number, cents and image count. The existing deferred constraints validate the complete set at commit. On failure, only newly created paths confirmed unreferenced are removed. Preserve uncertain files for operator inspection. The [04A guide](PHASE04A.md) describes recovery and remaining controls for Finance.

## Phase 04B · ledger 0013

[Migration](ledger/migrations/0013_finance.py) supersedes the deferred 2A approval controls. The application can read finance_usage and finance_balances and call finance_warnings, finance_action and finance_catalog. Direct financial writes remain revoked. Fixed SQL runs with a controlled search path, with no public execution grant. The private grant check locks a current grant against revocation and checks expiry after lock waits. Django supplies the actor from the session. The app credential is a trusted service identity and must never be shared with end users.

- The approval lock order is active actor, event, selected fund, request and grant. Member correction locks its owner, event and the same request. Under PostgreSQL READ COMMITTED, a fresh statement after the lock wait reads committed approvals. The latest revision and latest review must match, the owner must differ and the transition must still be eligible.
- Each event and fund balance starts from its own allocation. Each open expense reserves approved cents once. A closed group contributes its unreleased item's confirmed actual instead. Available cents can be negative. Different events share the same funding lock when they use the same source. The VP must see both balances before approval. A changed balance requires a fresh confirmation. The decision retains both signed snapshots.
- Derived warnings use receipt hashes, similar purchases and discrepancies in cents. A resolution is recorded with actor and time. Existing unresolved flags block approval. Reopening adds a returned review on the rejected revision so the original decision remains intact. A correction creates a new revision.
- Catalog changes compare the signed prior row under lock, retain names and terms, and audit old and new values. Deactivate obsolete records. Reassign active events before deactivating their default fund. The development app has no new payment, settlement, direct table or sequence grants.

## Phase 04C

- [0014](ledger/migrations/0014_balance_guard.py) checks aggregate event and source availability after an approval or allocation change. PostgreSQL sums bigint cents as numeric. The signed snapshot floor is −9,223,372,036,854,775,808 cents. Reject an unrepresentable result atomically and surface the range error. No historical row is converted. Final settlement can only increase availability up to the original allocation. A draft whose approvals exceed 9,223,372,036,854,775,807 cents must be split before submission. Settlement sums use numeric and Python integers before comparison.
- [0015](ledger/migrations/0015_payments.py) adds record_payment. The application can execute this fixed routine. No direct payment table or sequence write grant changes. The routine runs deferred reconciliation checks before leaving its restricted execution context, so the row locks need no additional caller privilege.
- Lock the active actor and existing group. Compare the latest event. For closure lock event budgets in ID order, then funding sources in ID order, then approved expenses in ID order. Group creation locks the selected expenses in ID order and checks prior assignment IDs and current eligibility again. Lock and recheck the active Finance grant. One live link per expense, one closure per group and final-state triggers remain in force.
- Record unique case-insensitive references per method at submission, with a transaction advisory lock on the method and normalized reference. Cancelled submissions retain their references. A hold records its optional reported amount in the associated per-request audit JSON. The payment event retains evidence, actor, timestamp and reason. Only closure sets confirmed amounts. Cancelled items retain their group and a release timestamp. Closed items stay assigned permanently.
- Approval remains in the Internal Log. The same finance_usage and finance_balances views switch from full approval to actual once at closure. A rejected allocation changes nothing. Hold, resume, cheque receipt and cancellation leave reservations intact. No separate mutable balance counter exists.

### Payment QA · migration 0016

Submission waits for the method and reference lock before checking the current Finance grant and capturing the shared event and audit timestamp. Expiry or revocation during the wait leaves the draft unchanged. A shortfall explanation is required exactly when actual cents are below approved cents. Django flags the affected field, record_payment rejects the allocation, and a table trigger protects direct writes. Existing history stays unchanged.
