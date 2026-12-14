# Learning log · Reimbursement System

Record personal practice separately from automation. Mark an exercise complete only after you can explain the outcome.

| Checkpoint | Personally completed, as reported | Codex work and observed state |
|---|---|---|
| 0C.1 | Activated the original virtual environment and completed the Terminal exercise. | Inspected the Mac and verified isolation. Replaced the active environment with a patched, locked one during 0C.3. |
| 0C.2 | Checked ignored files and completed the Git exercise through editing the README and inspecting the diff. | Initialized version control and verified private GitHub synchronization. At the start of 0C.3 the practice edit was already committed as 2eccaba. Personal staging and committing remain practice items. |
| 0C.3 | No personal exercises recorded yet. | Preserved the practice branch, configured Django and PostgreSQL, migrated, ran the automated suite and checked outage recovery. |

## Exercises to revisit

Run from the project folder. Keep the current foundation branch checked out for the first three.

1. **Find the active Python.** Run `.venv/bin/python -c 'import sys, django; print(sys.executable, django.get_version())'`. Explain why changing this project has left your Mac's default Python alone.
2. **Trace a page load.** Open [localhost](http://127.0.0.1:8000/) and click **Check again**. Read [the route](config/urls.py), [the database check](config/views.py) and [the template](templates/home.html) in that order. Predict which part reports a database outage.
3. **Inspect tests.** Run `.venv/bin/python manage.py showmigrations` and then `scripts/check`. Find the lines announcing creation and deletion of the test database. Why would testing against the development database be dangerous?
4. **Return to Git later.** Inspect `git show 2eccaba -- README.md` without switching branches. When ready, stop the server, check for a clean working tree and use `git switch practice/first-commit`. Add a second sentence in your own words. Follow [the practice guide](Milestone%200C.2%20-%20Git%20Practice.md) from the diff and staging steps. Use a new commit message, then `git switch -` to return to the previous branch. Do not recreate, amend, merge or push the practice branch.

For each completed exercise, note the date, your prediction, the observed result and one thing you can now explain.
