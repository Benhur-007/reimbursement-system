# Reimburse — expense and reimbursement management

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Reimburse is a self-hosted web application designed to help student clubs and small nonprofits manage expenses, preserve supporting evidence, and reconcile reimbursements. It began as an independent implementation of a business systems design inspired by a student organization's manual reimbursement process at Simon Fraser University.

Paper receipts, disconnected spreadsheets and informal status updates make it difficult to trace an expense from submission to payment. Reimburse brings that lifecycle into one system, with distinct member, finance reviewer, finance VP and administrator roles.

![Reimburse member overview with fictional purchases](docs/phase-07/overview.png)

## What it does

- **Expense tracking:** submit purchases with multiple receipt images, track status, and correct returned requests without losing history.
- **Finance review:** inspect receipts, flag discrepancies, record partial approvals and monitor budget and funding balances.
- **Reconciliation:** group approved expenses, record external payments and track holds, cancellations and differences.
- **Receipt assistance:** optional local Apple Vision OCR with six suggested fields, reviewed by a person before acceptance.
- **Reporting:** filter purchases and monthly financial activity, reconcile totals and export spreadsheet-safe CSV files.
- **Data protection:** role-based access, private file storage, database transaction controls and preserved audit history.

## Project status and evidence

This is a functional local portfolio implementation using fictional records. Organizational pilots, live adoption and production hosting have not yet been validated. It never initiates financial transfers.

| Documented verification | Result |
| --- | --- |
| Automated regression suite | 152 passing tests at the Phase 07 checkpoint |
| Synthetic receipt evaluation | 34/36 field matches across six receipts |
| Local performance sample | 370 ms p95 over 150 status reads, 500 fictional purchases, 10 concurrent sessions |
| Recovery | Database and private evidence restoration exercised |

See the detailed [verification record and limitations](docs/phase-07/verification.md), [OCR evaluation](PHASE05.md), and [development history](https://github.com/Benhur-007/reimbursement-system/pulls?q=is%3Apr+is%3Amerged). These are local, documented checks; the final privacy correction still awaits independent re-verification.

## Interface previews

| Finance review | Financial reporting |
| --- | --- |
| ![Finance review queue](docs/phase-04b/queue.png) | ![Finance reports](docs/phase-06/desktop.png) |

Explore the [member](docs/phase-04a/README.md), [finance](docs/phase-04b/README.md), [payments](docs/phase-04c/README.md) and [reporting](docs/phase-06/README.md) guides.

## Try the application

Follow the [fresh Mac setup](Milestone%200C.3%20-%20Foundation.md#reproduce-on-a-fresh-mac-checkout) and [local portfolio walkthrough](docs/phase-07/README.md). The demo starts an isolated fictional database and uses a temporary password. The current setup is verified on macOS; other platforms need verification.

## Contributing

Feedback, reproducible bug reports, documentation improvements and platform compatibility contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and [LICENSE](LICENSE).

## Development reference

**[Try the local portfolio demo](docs/phase-07/README.md)** · Run `scripts/demo` on the configured Mac for six fictional purchases and a guided settlement exercise. Control-C stops the disposable copy. [Verification and remaining risks](docs/phase-07/verification.md) · Independent final QA pending.

Members can submit individual purchases with private evidence, follow their requests and correct returned purchases. See the [member walkthrough](PHASE04A.md) and [Finance review and approval guide](PHASE04B.md). Finance can verify receipts and return requests. VPs can manage budgets and decide verified requests. Finance records external payments and reconciles each purchase in the [payments workspace](PHASE04C.md). The app never transfers money.

On first use, follow [2B setup and provisioning](ACCESS.md#set-up-on-the-configured-mac) to sync the image decoder, migrate the database and create fictional accounts. For earlier checkouts, also see [database setup and recovery](DATABASE.md#local-setup-and-interruption-recovery).

## Run on the configured Mac

```zsh
scripts/postgres start
.venv/bin/python manage.py migrate
# Optional, after first administrator setup on a fresh local installation
.venv/bin/python manage.py demo_events
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

Open [the local status page](http://127.0.0.1:8000/) or [sign in](http://127.0.0.1:8000/login/). Run `scripts/check` in a second terminal from this folder to verify the app, database grants and disposable PostgreSQL tests.

## Phase 06 · Finance reports

[Compare purchases, reconcile monthly activity and export CSV](docs/phase-06/README.md). No additional setup.

## Phase 05 · Optional receipt assistance

See the [setup and verification exercise](PHASE05.md). Manual review works with assistance disabled.

## Phase 04 closed

All three milestones are on main. [PR #5](https://github.com/Benhur-007/reimbursement-system/pull/5) delivered member submissions and corrections, [PR #6](https://github.com/Benhur-007/reimbursement-system/pull/6) added Finance review and approval, and [PR #7](https://github.com/Benhur-007/reimbursement-system/pull/7) completed external payment recording and reconciliation. See the [closure record](PHASE04C.md#phase-04-closure) for the approved commit and verification evidence.

## Project guide

- [Phase 04C payment guide](PHASE04C.md) · [Payment gallery](docs/phase-04c/README.md)
- [Phase 04B Finance guide](PHASE04B.md) · [Finance gallery](docs/phase-04b/README.md)
- [Phase 04A member guide](PHASE04A.md)
- [Product design and research](INTERFACE.md) · [Light and dark screenshot gallery](docs/phase-04a/README.md)
- [2B permissions, evidence and verification](ACCESS.md)
- [Database decisions, verification and read-only inspection](DATABASE.md)
- [Foundation setup and verification](Milestone%200C.3%20-%20Foundation.md)
- [Cumulative learning log](LEARNING.md)
- [Requirements and reconciliation examples](Milestone%200A%20-%20Requirements%20Assessment.md)
- [Approved architecture and learning plan](Milestone%200B%20-%20Technical%20Architecture.md)
- [Editable diagrams](Milestone%200B%20-%20Diagrams.md)
- [Local development environment](Milestone%200C.1%20-%20Development%20Environment.md)
- [Git practice](Milestone%200C.2%20-%20Git%20Practice.md)
- [Development instructions](AGENTS.md)

The approved stack is Python, Django templates, HTML, CSS, JavaScript and PostgreSQL. The manual workflow comes first. Receipt analysis is optional and subject to human review.
