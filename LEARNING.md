# Learning log · Reimbursement System

Record personal practice separately from automation. Mark an exercise complete only after you can explain the outcome.

| Checkpoint | Personally completed, as reported | Codex work and observed state |
|---|---|---|
| 0C.1 | Activated the original virtual environment and completed the Terminal exercise. | Inspected the Mac and verified isolation. Replaced the active environment with a patched, locked one during 0C.3. |
| 0C.2 | Checked ignored files and completed the Git exercise through editing the README and inspecting the diff. | Initialized version control and verified private GitHub synchronization. At the start of 0C.3 the practice edit was already committed as 2eccaba. Personal staging and committing remain practice items. |
| 0C.3 | No personal exercises recorded yet. | Preserved the practice branch, configured Django and PostgreSQL, migrated, ran the automated suite and checked outage recovery. |

## Exercises to revisit

Run from the project folder. Use a checkout with the configured database schema for the first three.

1. **Find the active Python.** Run `.venv/bin/python -c 'import sys, django; print(sys.executable, django.get_version())'`. Explain why changing this project has left your Mac's default Python alone.
2. **Trace a page load.** Open [localhost](http://127.0.0.1:8000/) and click **Check again**. Read [the route](config/urls.py), [the database check](config/views.py) and [the template](templates/home.html) in that order. Predict which part reports a database outage.
3. **Inspect tests.** Run `.venv/bin/python manage.py showmigrations` and then `scripts/check`. Find the lines announcing creation and deletion of the test database. Why would testing against the development database be dangerous?
4. **Return to Git later.** Inspect `git show 2eccaba -- README.md` without switching branches. When ready, stop the server, check for a clean working tree and use `git switch practice/first-commit`. Add a second sentence in your own words. Follow [the practice guide](Milestone%200C.2%20-%20Git%20Practice.md) from the diff and staging steps. Use a new commit message, then `git switch -` to return to the previous branch. Do not recreate, amend, merge or push the practice branch.

For each completed exercise, note the date, your prediction, the observed result and one thing you can now explain.

## 2A · SQL and database exercises for later

No personal practice recorded for this checkpoint. Codex used fictional records on disposable PostgreSQL. The examples below work with the [inspection login](DATABASE.md#read-only-inspection). An empty development database is expected. Test rows disappear when the suite ends.

1. **Trace a purchase.** In the [editable ERD](Milestone%200B%20-%20Diagrams.md) find the stable request ID, revision number, image position and charged fund. Compare the event’s default fund with the fund on the expense. Why could those differ?
2. **Count purchases without multiplying money.** Predict the result for two requests, three revisions and four images. Then run this query. Compare it to [the correction test](ledger/test_submissions.py). Why would summing cents after joining images be wrong?

```sql
WITH latest AS (
    SELECT DISTINCT ON (request_id) request_id, requested_cents
    FROM ledger_revision
    ORDER BY request_id, number DESC
)
SELECT count(*) AS purchases, sum(requested_cents) AS latest_requested_cents,
       (SELECT count(*) FROM ledger_revision) AS revisions,
       (SELECT count(*) FROM ledger_receiptimage) AS images
FROM latest;
```

3. **Find mismatches.** For a closed group this query should return no rows. Explain why both counts matter when the actual amount can be zero. In [the financial tests](ledger/test_finance.py) find what happens when 8,500 and 4,000 cents are allocated against 12,400 confirmed cents.

```sql
SELECT g.id, g.confirmed_total_cents, sum(i.actual_cents) AS allocated_cents
FROM ledger_paymentgroup g
JOIN ledger_groupitem i ON i.group_id = g.id
WHERE g.status = 'closed' AND i.released_at IS NULL
GROUP BY g.id, g.confirmed_total_cents
HAVING count(*) <> count(i.actual_cents)
    OR sum(i.actual_cents) IS DISTINCT FROM g.confirmed_total_cents;
```

4. **Try the arithmetic without stored data.** Predict the two reductions for the group. Change the first actual to NULL and inspect the count before trusting the sum.

```sql
WITH examples(requested, approved, actual) AS (
    VALUES (10000, 9000, 8500), (4000, 4000, 4000)
)
SELECT count(actual) AS known, sum(requested - approved) AS internal_reduction,
       sum(approved - actual) AS external_reduction, sum(actual) AS paid
FROM examples;
```

5. **Explain a retry.** Read the unique constraints on submission keys and unreleased group items in [the models](ledger/models.py). Compare those with [the deferred SQL checks](ledger/migrations/0005_financial_constraints.py). Which checks can look at one row, and which must wait for the whole transaction?

## 2B · Exercises for later

No personal exercise recorded. Use the [fictional setup](ACCESS.md#set-up-on-the-configured-mac) and private browser windows.

1. Sign in as a member. Try opening `/roles/` directly. Compare the response to the missing menu link. Locate the second check inside the PostgreSQL function in [0009](ledger/migrations/0009_account_access.py).
2. In a separate session, grant the member Finance access with a short expiry. Compare a role with an expiry to one that was revoked. Why does the last permanent administrator need a permanent replacement?
3. Stage a tiny fictional PNG as a member. Open the download path as a different administrator. Predict what changes if that administrator also receives Finance access. Explain why a staged image and submitted evidence differ.
4. Run `.venv/bin/python manage.py test ledger.test_evidence`. Follow the failed second write and failed commit tests. Explain why deleting every file in the directory would destroy prior evidence.
5. Read the [role race test](accounts/test_access.py). Predict what would happen if each administrator checked the other grant before either committed. Find the lock that serializes those checks.

## 2B QA · Exercises for later

1. Read [the grayscale round trip](ledger/test_evidence.py). Why would checking image dimensions and a digest alone miss a receipt whose text had turned white?
2. Compare `fern` and `ｆｅｒｎ` in [the login tests](accounts/test_login.py). Sketch the counters if an earlier success finishes after four later attempts, then after a new window starts.
3. Follow [the restricted login test](accounts/test_rehash.py). Explain why both password verification and a comparison with the stored hash are needed. Which role can update the login timestamp, and which can execute the upgrade function?

## Phase 03 · Interface practice

No personal practice recorded yet. Start with [the portal and walkthrough](INTERFACE.md). Use only fictional data. For each exercise write down one prediction, what happened and one change you would test next.

1. **Figma.** In a new personal practice file sketch a 390 px member tracker and a 1366 px reviewer queue. Use Auto Layout to stack a row on mobile. Make variants for correction and rejection. Show which one permits editing. Leave the course prototype untouched.
2. **HTML and CSS.** Inspect [the payment table](templates/preview/expenses.html). Trace the caption, column headers and row headers. In browser developer tools resize from 1024 to 390 px. Toggle the rule for `td::before` in [the stylesheet](static/portal.css). Which labels would be lost?
3. **Django templates.** Trace `/preview/queue/` through [the routes](config/urls.py), [screen permissions](ledger/previews.py), [navigation](templates/base.html) and [queue template](templates/preview/queue.html). Predict what an administrator without Finance access sees at the direct URL. Test with the fictional accounts from [setup](ACCESS.md#set-up-on-the-configured-mac).
4. **JavaScript and accessibility.** At phone width open Menu with Enter, Tab to a link and press Escape. Inspect `hidden`, `aria-expanded` and keyboard focus. Disable JavaScript and reload. Explain why navigation still works. Compare the file count check in [portal.js](static/portal.js) with server validation and the six-file test in [the browser journey](accounts/test_portal.py).
5. **Usability.** Give a classmate the fictional screenshots only. Ask them to find the amount Fern received for supplies, explain both reductions and say whether storing a receipt sends it to Finance. Record time, first click and any hesitation without identifying the participant. Sketch one revision and repeat. Expected answers are $85, $10 for personal items, $5 for delivery and no submission.

## Phase 04A · Follow one dollar through a correction

1. Follow the [local demo setup](PHASE04A.md). Use fictional receipts. Submit $41.60 with two images and choose **Submit and add another**. Check that the event and email stayed while purpose, images and amount cleared. Submit $212.48. Find the two references and the $254.08 total on an initially empty dashboard.
2. In a second fictional session, open the first detail URL. Predict the HTTP result and compare it with a Finance reviewer’s separate evidence access.
3. Run `.venv/bin/python manage.py test ledger.test_member`. Follow `test_return_replace_history_and_stale_forms` and `test_simultaneous_retry_and_competing_corrections`. Identify the exact line where a stale ticket loses. Why does the successful retry return a reference instead?
4. With the read-only connection, run the query below. Compare the number of revisions, images and purchases. Explain why summing after joining the image table would overstate the claim.

```sql
SELECT DISTINCT ON (request_id) request_id, number, requested_cents, image_count
FROM ledger_revision
ORDER BY request_id, number DESC;
```

## Phase 04A · Which image changed?

Use the [gallery](docs/phase-04a/README.md) to match the returned message to its checkbox and then find the original download. In [the receipt regression](ledger/test_member.py), predict what happens when the owner instead keeps only image 2 and adds one new file. Run the test below. Explain why the same file has two valid image numbers and why a second member still gets 404.

```zsh
.venv/bin/python manage.py test ledger.test_member.MemberPageTests.test_positions_follow_revision_even_when_file_numbers_differ
```

Select **Needs correction** on the overview. Why do the $32.00 and $254.08 status totals stay visible when only one row matches? Try **Dark**, refresh and then switch to **Auto**. At 200% text size, find the correction from the keyboard and read the requested amount. Explain why checking only the page width could miss digits stacked vertically.

**Navigation exercise.** With a fictional VP account, open Review queue and press Tab from its navigation link. Identify which mark stays with the current page and which moves with keyboard focus. On a phone-sized viewport, repeat inside Menu and press Escape. Confirm focus returns to Menu. Open Account settings in the phone menu. Predict where focus will go after each of two Escape presses, then try it.

## Phase 04B · Two approvals, one balance

An approval reserves club money. A member has not received it yet. Two events may have separate budgets but draw from one funding source. Locking only the requests would let two VPs rely on the same old balance.

**Try it with fictional data.** Create a $50 fund and two $100 event budgets using that fund. Submit distinct purchases of $30 and $25 with different images. Verify both and open their VP decisions in separate tabs. Approve $30. Try confirming $25 in the older tab.

Predict what happens before refreshing. The new fund balance is $20, so the earlier confirmation must fail. Confirm again with an explanation for the $5 overrun. Check the Internal Log for $55 approved, $55 reserved and $0 reimbursed. The fund has -$5 available. The two event balances are $70 and $75. Sign in as the member and confirm that the overrun explanation is private.

Trace the [shared fund test](ledger/test_workflow.py) to [finance_action](ledger/migrations/0013_finance.py). Find the fund lock and the later balance read. Explain why two approvals on different purchases still have to wait for each other.

## Phase 04C · When does a reservation change?

Use fictional data and different member and Finance accounts. Submit $100 and $40. Approve $90 and $40. Group both expenses and record a cheque requisition. Record $125 on hold with the breakdown unknown. How much remains reserved?

Record receipt and try a handoff of $124 with $85 and $40 allocated. Confirm that nothing closed. Then record the correct $125 with an explanation for the $5 difference. The member should see two distinct reasons on the first purchase, one for the $10 internal reduction and one for the $5 external reduction. The other purchase was paid in full.

Trace finance_usage in migration 0013. Identify why the reservation stays $130 during the hold, why the budget regains $5 exactly once, and why reopening a cancelled draft cannot double the spending. Try the separate $41.60 and $212.48 example and verify the full $254.08.

**Check your allocation.** Enter a reduction reason on the fully paid $40 item. Try to close the group and check that no item was saved. Clear that reason, keep the explanation for the $85 item and retry. Compare the member messages.

## Phase 05 · Follow one wrong digit

Run the [assisted verification exercise](PHASE05.md). Trace a suggested total through the comparison screen, the signed human review and the VP decision. Explain why changing a suggestion cannot reserve funds.

## Phase 07 · Explain the settlement yourself

On the Mac, use the [owner walkthrough](docs/phase-07/README.md). Before correcting the mismatch, predict the available event budget. Follow the payment route in [urls.py](config/urls.py) through [Step.clean and save](ledger/payments.py), [record_payment](ledger/migrations/0015_payments.py), [the follow-up checks](ledger/migrations/0016_payment_checks.py) and [reporting](ledger/reports.py). Explain how a cancelled item, a blank allocation and a confirmed zero differ. Repeat the correction by keyboard. Record your prediction, actual figures and any confusing step. No owner completion recorded.

**Privacy exercise.** Run `.venv/bin/python manage.py test ledger.test_delivery.TemporaryGrant` on the configured Mac. Sketch the roles before, during and after the receipt lookup. Why would two matching snapshots still let an image escape if the lookup used a temporary role?
