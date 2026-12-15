# Reimbursement System

An independent learning and portfolio project inspired by Ascend SFU. All users, receipts and financial records are fictional.

The planned app lets members submit purchases and track reimbursements. Finance verifies evidence, the Finance VP makes decisions, and staff record external payments. Requested, approved and paid amounts remain separate so every difference can be explained. The app never transfers money.

**Phase 02 closed at 6fcea2b.** Phase 03 adds a responsive portal for local accounts, role administration and private receipt storage. [Review the screens and screenshots](INTERFACE.md). Purchase, decision and payment screens are labelled design previews. Financial writes remain disabled.

On first use, follow [2B setup and provisioning](ACCESS.md#set-up-on-the-configured-mac) to sync the image decoder, migrate the database and create fictional accounts. For earlier checkouts, also see [database setup and recovery](DATABASE.md#local-setup-and-interruption-recovery).

## Run on the configured Mac

```zsh
scripts/postgres start
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

Open [the local status page](http://127.0.0.1:8000/) or [sign in](http://127.0.0.1:8000/login/). Run `scripts/check` in a second terminal from this folder to verify the app, database grants and disposable PostgreSQL tests.

## Project guide

- [Phase 03 design, review walkthrough and screenshots](INTERFACE.md)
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

The approved stack is Python, Django templates, HTML, CSS, JavaScript and PostgreSQL. The manual workflow comes first. Receipt analysis will be optional and subject to human review.
