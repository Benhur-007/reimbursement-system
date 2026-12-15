# 0C.3 · Local Django foundation

This is the historical 0C checkpoint. On the 2A branch, follow [current setup and checks](DATABASE.md) first.

## Run the existing setup

From the project folder on this Mac, on a branch containing the foundation, run these commands if the page isn't already open.

```zsh
scripts/postgres start
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

Open [the status page](http://127.0.0.1:8000/). **Check again** makes a fresh request. Django runs a read-only `SELECT 1` and returns 200 on success or a generic 503 when the database is unavailable. This checks connectivity only. No reimbursement data or credentials appear.

Stop a server you started in Terminal with Control-C. Use `scripts/postgres status` to inspect PostgreSQL and `scripts/postgres stop` to stop this cluster when finished. Don't launch a second copy of the web server on an occupied port. PostgreSQL has no login item or network listener.

## Verify a change

Run `scripts/check` from the root with PostgreSQL running. The script uses the project's environment. It checks Ruff lint and formatting, Django configuration, missing or unapplied migrations and seven tests including Playwright in installed Chrome. These are local checks. No paid runners or GitHub workflow changes are required.

| Connection | Permissions and purpose |
|---|---|
| foundation_app | Normal server access to foundation_dev. Can use application tables but cannot create them. |
| foundation_owner | Used by the migrate command to change the schema. |
| foundation_tester | Cannot connect to foundation_dev. Django creates and removes test_foundation for the test run. Test accounts live there only. |

**Verified locally.** Sixteen migrations applied. All seven tests passed, including the desktop and mobile layouts. A real stop and restart produced 503 then 200. No test database or development users remained. Independent QA passed all seven tests at 18c2460 with zero blockers. Project HQ approved the source. On 14 December 2026, [PR #1](https://github.com/Benhur-007/reimbursement-system/pull/1) merged at b416313 after a head SHA check. Local main matched the reviewed tree. Ruff, migration checks and all seven tests passed again. The local practice branch stayed at 2eccaba. **0C closed.**

## Reproduce on a fresh Mac checkout

Only for a new checkout. Keep the project path short enough for a Unix socket. Use installed Chrome and Python 3 with pip to bootstrap [uv](https://docs.astral.sh/uv/guides/install-python/). Place the signed [Postgres.app 17](https://postgresapp.com/downloads.html) bundle in `.local/Postgres.app` after creating `.local`, or set `PG_BIN` to an existing PostgreSQL 17 bin directory. Use the same location for later starts. No need to open the app.

```zsh
mkdir -m 700 .local
python3 -m pip install --target .local/bootstrap 'uv==0.13.15'
export UV_PYTHON_INSTALL_DIR="$PWD/.local/python" UV_CACHE_DIR="$PWD/.local/cache"
.local/bootstrap/bin/uv python install 3.14.11 --no-bin
.local/bootstrap/bin/uv sync --locked --managed-python
# Verify the PostgreSQL binaries are in place before continuing.
scripts/postgres init
.venv/bin/python manage.py migrate
scripts/check
```

For later dependency checks repeat the export line and run `.local/bootstrap/bin/uv lock --check` and `.local/bootstrap/bin/uv pip check`. The lock file records exact packages. This environment uses uv instead of the pip exercise from 0C.1. The original pip-only environment was preserved at `.local/venv-0c1` on the setup Mac. Leave that copy inactive.

## Boundaries and follow-up risks

- Python 3.14.11, Django 5.2.20 LTS, Psycopg 3.3.10 and PostgreSQL 17.12 were verified together. [Django supports Python 3.14 from 5.2.8](https://docs.djangoproject.com/en/5.2/faq/install/). Ruff 0.17.7 and Playwright 1.66.0 are development tools.
- The project owns a minimal [Django user model](https://docs.djangoproject.com/en/5.2/topics/auth/customizing/#using-a-custom-user-model-when-starting-a-project) from its first migration. This avoids changing user tables later. No login screens, Finance roles, claim models or payments exist yet. Django staff access must never imply Finance authority.
- The BUS 362 design and 0B diagrams guide future work. Keep approvals human, records internal and evidence private. Before adding audit history, restrict its grants explicitly. The original defaults allow updates and deletes. Track this, migration metadata permissions and interrupted initialization in [2A](DATABASE.md).
- Keep fictional data only. Debug is off, hosts are local, and credentials and database files stay in the ignored, private `.local` directory. Do not share it, delete it to clear caches, or run `git clean -fdx`. The Mac account owns all local credentials. This setup is unsuitable for production. Revisit secrets, backups, TLS and deployment checks before hosting.
