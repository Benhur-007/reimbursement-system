# Phase 05 · Assisted verification

## Enable on this Mac

Run the [normal setup](README.md) including migrations. For optional recognition, use the installed Swift compiler and macOS Vision framework. Build the helper locally and restart Django. From the project root on the configured Apple silicon Mac, run

```zsh
swiftc -target arm64-apple-macosx14.0 -module-cache-path .local/vision-cache scripts/receipt-ocr.swift -o .local/receipt-ocr
.venv/bin/python manage.py evaluate_receipts
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

The ignored executable enables `RECEIPT_PROVIDER=apple_vision` by default on macOS. Set `RECEIPT_PROVIDER=off` before starting Django for manual verification. Missing helpers, other operating systems and unknown settings also default to manual. `RECEIPT_MODEL` accepts `accurate` (default) or `fast`. The installed OS supplies the underlying OCR model. No Python dependency, account, token, download or paid service is needed. A sandbox that blocks Vision can still run the manual workflow.

## What happens when Finance chooses Read receipts

1. **OCR** — [Vision](scripts/receipt-ocr.swift) recognizes English text on this Mac. Django sends only verified image bytes through a pipe. The helper discards low-confidence observations and joins labels and prices on the same line. It has no credentials, tools for taking actions or financial data connection.
2. **Field extraction** — [Python rules](ledger/recognition.py) try the first line for merchant, match dates and labelled amounts, and look for an exact active category name ignoring case. Conflicting values stay blank. The [endpoint](ledger/analysis.py) validates types, category, date and integer CAD cents, then checks the request and receipt arithmetic. Printed instructions are inert text. The review page labels each draft, missing value and warning.
3. **Human verification** — Fill empty fields leaves existing entries alone and clears confirmation. Inspect every image, correct the fields and confirm separately. The existing server and database checks still require warning resolutions. Return unclear evidence for correction. Only a separate VP decision can approve spending.

A failed helper, invalid result or 15-second provider timeout leaves the form available. Retry manually if appropriate. An image without an unambiguous date or labelled amount is flagged by image number even when other images supply all six fields. Check every original. A retry clears old hints while preserving validation messages.

The server checks the original database session, authentication hash, exact Finance grants and review state again after extraction. A new login or equivalent replacement grant cannot rescue a pending draft. Sign-out also clears open suggestions in tabs supporting BroadcastChannel. The audit records `delivered` when the server releases fields, `discarded_auth` for invalidated access or `discarded_revision` for a stale review. Delivery does not prove the browser rendered the response. Earlier `suggested` entries describe extraction only.
Ledger 0017 stores actor, revision, ordered image IDs, provider, mode, time, duration, outcome and image count. The web role can read and insert only. OCR text and raw drafts are transient. A future provider must be explicitly registered in [server settings](config/settings.py) and accept image bytes, active categories and model. Return the six draft fields as strings, omitting unknowns. Use `Recognition` to include zero-based indexes of unreadable inputs. Keep the same validation, privacy and timeout boundaries.

## Evaluation · 16 December 2026

The [evaluation command](ledger/management/commands/evaluate_receipts.py) generates six labelled images in memory. Apple Vision accurate mode and local rules matched **34/36 expected values (94.4%)**, including one correctly absent tax. Of 35 expected nonblank values, 33 matched and two were omitted. Four drafts matched completely. The manual reference is the labelled data. No timed human study was performed.

| Field | Exact | Limitation |
|---|---:|---|
| Merchant, date, subtotal and total | 6/6 each | Clean printed English samples only |
| Tax | 5/6 | Split GST and PST require manual reconciliation |
| Category | 5/6 | Poster copies did not literally say Printing |

Provider times in sample order were 4.498, 1.236, 0.602, 0.261, 0.321 and 0.289 seconds, averaging 1.201 seconds including process startup. CAD $0 API fees per purchase, no retries. Local compute costs were unmeasured. This small development set informed the date parser. Results do not estimate accuracy for handwriting, glare, real photos or other OS versions.

Three additional live probes passed for no usable fields, conflicting totals across images and printed instructions. A separate restricted web check used two fictional images showing $47.60 against a $41.60 request and $40.00 plus $1.60 tax. Both warnings appeared. An unresolved submission failed. Correcting the entry in the test created one review and zero approvals, with balances unchanged. The old ticket could no longer retrieve suggestions. For actual inconsistent evidence, request clarification from the member.

## Exercise

Open a review in two tabs and try a legible synthetic receipt alongside a blank image. Check the numbered warning, then sign out in the second tab. Confirm that Fill empty fields is unavailable. See the [two-tab regression](ledger/test_finance_browser.py) for a repeatable sign-out while analysis is pending.

Use a fictional $41.60 receipt and request $40.00. In another account with Finance access, open the request and choose Read receipts. Compare the [example](docs/phase-05/desktop.png) with the original, fill empty fields and correct any errors. Confirm only after checking every image. Explain the difference when prompted. Check that the Internal Log remains unchanged before a VP decision. Repeat manually with assistance disabled.

Reproduce the simulated discrepancy and timeout with `MEMBER_SCREENSHOTS=1 .venv/bin/python manage.py test ledger.test_finance_browser`. Captures go to ignored .local/04a/ alongside the other Finance journeys.
