# Reimbursement System

An independent learning and portfolio project inspired by Ascend SFU. All users, receipts and financial records are fictional.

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
