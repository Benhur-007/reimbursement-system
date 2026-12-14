# Milestone 0C.1 · Development environment

**Checked 14 December 2026 · macOS 26.6.2 · Apple Silicon (arm64) · zsh**

| Checkpoint | Scope | Status |
|---|---|---|
| 0C.1 | Local tools and isolated Python environment | Verified for learning and 0C.2 |
| 0C.2 | Git and GitHub | Next. Exclude `.venv/`, `.DS_Store`, secrets, uploads and course references before staging files. |
| 0C.3 | Django foundation, PostgreSQL connection and baseline tests | Later. Use a current Python patch before installing project packages. |

## What works now

| Tool and purpose | Observed result |
|---|---|
| Python runs the application. The built-in `venv` tool isolates project packages. | A fresh Terminal finds Python.org 3.12.6. The project's new `.venv` uses this interpreter. Activation, isolation, decimal arithmetic and deactivation passed. |
| pip manages Python packages. | Project pip 24.2 is the only installed package. The dependency check passed. Base pip 25.1.1 and global Ruff 0.12.0 are separate. Use `python -m pip` in the environment. |
| VS Code edits files and provides a terminal. | 1.141.2 arm64. Command-line version and app signature verified. The [Microsoft Python extension](https://code.visualstudio.com/docs/python/python-tutorial) was absent from the default extensions folder. Optional later for debugging and selecting `.venv/bin/python`. |
| Apple Command Line Tools provide Git and build tools. Homebrew manages optional software. | Tools 16.2, SDK 15.2, Homebrew 4.5.9. Clang read a standard header. Homebrew reported its version and installed packages. No upgrade or full Xcode installation needed for this checkpoint. |
| Git tracks changes. GitHub CLI can manage remote work. | Git 2.39.5 and `gh` 2.91.0 respond in Terminal. No repository, sign-in or remote configuration performed. |

## Try it in Terminal

Run one line at a time. Predict which Python will answer after activation.

```zsh
cd "$HOME/Desktop/Vibe Lab/Reimbursement System"
python3 -c 'import sys; print(sys.executable)'
source .venv/bin/activate
python -c 'import sys; print(sys.executable); print(sys.prefix != sys.base_prefix)'
python -m pip --version
python -m pip check
deactivate
python3 -c 'import sys; print(sys.executable)'
```

The middle path should end in `.venv/bin/python` and the comparison should print `True`. pip should point inside `.venv`. The first and last paths should match. Activation changes only this Terminal session. You can also run `.venv/bin/python` directly.

**To reproduce this checkpoint on a fresh copy**, enter the project folder with Python 3.12 available and run `python3.12 -m venv .venv` once, then repeat the checks. The folder already exists on this Mac. Recreate environments locally when moving the project or changing interpreters. [Python virtual environments](https://docs.python.org/3.12/library/venv.html)

## Before 0C.3

1. **Choose a patched Python.** Python 3.13 was an initial candidate and was absent. Leave Apple's 3.9.6 and the separately managed 3.14.0 outside the normal command path alone. Both 3.12.6 and 3.14.0 passed temporary isolation checks, but [Django supports the latest patch of each Python line](https://docs.djangoproject.com/en/5.2/faq/install/). Recheck existing versions first. If needed, seek approval for the current [Python.org macOS 3.14 installer](https://www.python.org/downloads/macos/) and recreate the disposable environment using `python3.14 -m venv .venv` in a fresh location. Python 3.12 now gets [source-only security releases](https://www.python.org/downloads/release/python-31216/). No extra Python version manager is needed.
2. **Install PostgreSQL once, with approval.** No server, client, standard installation or default listener was detected. Prefer the single-version [Postgres.app 17 download](https://postgresapp.com/downloads.html). It bundles the server and `psql` client. Check both versions via the bundled tools before initializing anything. Skip permanent shell changes and a second Homebrew installation. [Django’s database requirements](https://docs.djangoproject.com/en/5.2/ref/databases/) cover PostgreSQL 17.
3. **Add project packages locally.** Choose the latest supported Django 5.2 LTS patch (at least 5.2.8 for Python 3.14) and compatible Psycopg 3 for the database connection. Record exact tested versions then. Django, Psycopg and Playwright are absent from this environment. No connection, application or test suite was attempted.

**Later tools.** Chrome 159.0.8154.58, Firefox 143.0.4 and Excel 16.115 were detected by app metadata. DBeaver and Postman were not found in the usual application folders. Add them for SQL and API exercises when needed. Docker, Node.js, cloud accounts and paid services are unnecessary for this setup.
