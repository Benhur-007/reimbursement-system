# Milestone 2A · PostgreSQL implementation

Branch `codex/2a-database` starts at b416313. [Foundation review and closure](Milestone%200C.3%20-%20Foundation.md) · [Business rules](Milestone%200A%20-%20Requirements%20Assessment.md) · [Architecture](Milestone%200B%20-%20Technical%20Architecture.md)

## Scope and decisions before migration

- BUS 362 report pp. 4, 21–28, 36 and presentation slides 10–11, 33 plus instructor feedback were checked locally. Keep private sources out of Git. The final 0A/0B rules govern where the prototype differs.
- Include event budgets and funding sources explicitly. Keep the event's default distinct from the fund actually charged. Scope names to a term for recurring events and term-opening fund balances. Use integer CAD cents. Derive balances later.
- Preserve a stable owner and request across corrections. Version the purchase details and ordered evidence together. Later reviews must identify that exact revision. A return allows correction. Rejection needs a VP reopening first.
- Internal records drive reports. Sheets export and report files are deferred. Finance creates a requisition for one payee through a payment group, with a unique cheque number before submission. Keep requested, approved and final paid amounts separate. No workflow, external payments or AI in this change.
- Proposed local changes use existing Django, Psycopg and PostgreSQL only. Harden bootstrap and existing grants, deny runtime writes to schema history, restrict audit records to append and read, and add an inspection login limited to selected fictional data. Keep the private Unix socket. Optional DBeaver and a Unix socket JDBC adapter are separate learning tools. No installations or TCP listener planned.

## Resume

0C verified and merged. Bootstrap recovery, permission migration 0001 and two PostgreSQL role tests passed. Next migrate and test business records incrementally. Check `git status -sb`, `git log -4 --oneline`, `scripts/postgres status` and `.venv/bin/python manage.py showmigrations` before continuing. Inspect unstaged work before repeating a step. Re-run `scripts/check` after migrations. Update the editable ERD, learning log and remaining risks before independent review.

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
