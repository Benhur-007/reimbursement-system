# Milestone 2A · PostgreSQL implementation

Branch `codex/2a-database` starts at b416313. [Foundation review and closure](Milestone%200C.3%20-%20Foundation.md) · [Business rules](Milestone%200A%20-%20Requirements%20Assessment.md) · [Architecture](Milestone%200B%20-%20Technical%20Architecture.md)

## Scope and decisions before migration

- BUS 362 report pp. 4, 21–28, 36 and presentation slides 10–11, 33 plus instructor feedback were checked locally. Keep private sources out of Git. The final 0A/0B rules govern where the prototype differs.
- Include event budgets and funding sources explicitly. Keep the event's default distinct from the fund actually charged. Scope names to a term for recurring events and term-opening fund balances. Use integer CAD cents. Derive balances later.
- Preserve a stable owner and request across corrections. Version the purchase details and ordered evidence together. Later reviews must identify that exact revision. A return allows correction. Rejection needs a VP reopening first.
- Internal records drive reports. Sheets export and report files are deferred. Finance creates a requisition for one payee through a payment group, with a unique cheque number before submission. Keep requested, approved and final paid amounts separate. No workflow, external payments or AI in this change.
- Proposed local changes use existing Django, Psycopg and PostgreSQL only. Harden bootstrap and existing grants, deny runtime writes to schema history, restrict audit records to append and read, and add an inspection login limited to selected fictional data. Keep the private Unix socket. Optional DBeaver and a Unix socket JDBC adapter are separate learning tools. No installations or TCP listener planned.

## Resume

0C verified and merged. Next implement local setup recovery and permission checks, then migrate and test business records incrementally. Check `git status -sb`, `git log -4 --oneline`, `scripts/postgres status` and `.venv/bin/python manage.py showmigrations` before continuing. Inspect unstaged work before repeating a step. Re-run `scripts/check` after migrations. Update the editable ERD, learning log and remaining risks before independent review.
