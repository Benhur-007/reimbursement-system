# Milestone 0B · Editable system diagrams

[Requirements](Milestone%200A%20-%20Requirements%20Assessment.md) · [Architecture](Milestone%200B%20-%20Technical%20Architecture.md)

**Design baseline.** These describe the intended system. The [2B checkpoint](ACCESS.md) adds accounts, role management and private evidence to the status page. Section 3 separates the migrated schema from later work. Member submission and correction are live in 04A. Finance review and approval are live in 04B. 04C records external payment outcomes. Edit the Mermaid text below in this file. Use a Mermaid-capable Markdown preview or [GitHub’s Markdown viewer](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams) when available. The older PNG is an overview only.

## Running foundation · 0C.3

```mermaid
flowchart LR
    Local[Local browser] -->|GET /| View[Django home view]
    View -->|SELECT 1| Database[(PostgreSQL)]
    View -->|Connected or unavailable| Template[Home template]
    Template -->|HTTP 200 or 503| Local
```

## Running access and storage · 2B

```mermaid
flowchart TD
    Operator[Local operator] -->|Provision member or first admin| DB[(PostgreSQL)]
    Browser[Browser] -->|Credentials and CSRF token| Gate[Normalize username and reserve attempt]
    Gate -->|Within both limits| Login[Django login and session]
    Gate -->|Limit reached| Retry[HTTP 429]
    Login -->|Verified outdated hash only| Rehash[Restricted upgrade function]
    Rehash -->|Replace only matching active account hash| DB
    Login --> DB
    Login --> Roles[Check live administrator grant]
    Roles -->|Serialized change and audit| DB
    Login --> Validate[Bound and decode JPEG or PNG]
    Validate --> Stage[Re-encode and reserve private key]
    Stage -->|Insert staged reference| DB
    Stage -->|Exclusive create| Files[(Private directory)]
    Login --> Read{Owner of stage or purchase, or Finance on submitted evidence?}
    Read -->|No| Deny[Log denial and return 404]
    Read -->|Yes| Check[Check digest and log access]
    Files --> Check
    Check -->|Verified attachment| Browser
```

The server takes the actor from the session. An administrator needs a separate Finance grant for other members' submitted files. Private stages are visible only to their owner. The 04A submission transaction links evidence to a revision.

## Running interface · Phase 04C

```mermaid
flowchart TD
    Browser[Browser] --> Public[Local status and sign-in]
    Public --> Session[Authenticated session]
    Session --> Member[Overview and private receipts]
    Member --> Storage[2B staging and authorized downloads]
    Session --> Grants{Current grants}
    Grants -->|Administrator| Access[Active accounts and audited grants]
    Member --> Personal[Own purchases and revision history]
    Member --> Form[Signed new or correction form]
    Form --> Signed{Owned target and valid signed action?}
    Signed -->|No| Retry[Show error or reopen latest]
    Signed -->|Yes| Prior{Owner already used this key?}
    Prior -->|Yes| Personal
    Prior -->|No| Check{Current revision, eligible action and valid fields and count?}
    Check -->|No| Retry
    Check -->|Yes| Lock[Lock retry key and recheck saved result]
    Lock -->|Saved| Personal
    Lock -->|New action| Evidence[Verify selected files and stage uploads in transaction]
    Evidence -->|Failure| Retry
    Evidence --> Save[Lock owner and recheck key, event, request and files]
    Save -->|Commit revision, evidence and audit| Personal
    Save -->|Roll back and check new files| Retry
    Grants -->|Finance reviewer or VP| Staff[Review queue, Internal Log and balances]
    Grants -->|VP only| Catalog[Manage budgets, funds and categories]
    Grants -->|Missing required grant| Denied[HTTP 403]
    Staff --> Draft[Group eligible expenses by payee]
    Draft --> Payment[Record external milestones and holds]
    Payment -->|Stopped and unpaid or cancelled draft| Draft
    Payment -->|Evidence and balanced allocations| Closed[Record final allocations]
    Closed --> Personal
    Closed --> Staff
    Staff --> Review[Inspect current evidence on another member’s claim]
    Review -->|Return with reason| Personal
    Review -->|Verify and resolve warnings| Ready[Ready for VP]
    Ready -->|VP return or reject| Personal
    Ready -->|VP approves| Expense[One approved expense]
    Expense --> Personal
    Expense --> Staff
```

See [04C](PHASE04C.md) for external recording. A VP may perform both steps on a different member’s purchase. Opening a page never moves a request. See [04B](PHASE04B.md).

### Approval and correction serialization

```mermaid
sequenceDiagram
    participant VP
    participant App as Django
    participant DB as PostgreSQL
    VP->>App: Open a verified revision
    App->>DB: Read review and term balances
    App-->>VP: Signed record and available amounts
    VP->>App: Confirm amount, source and reasons
    App->>App: Check session, ticket, fields and image digests
    App->>DB: finance_action
    DB->>DB: Lock actor, event, fund, request and current grant
    Note over DB: Correction also locks the request and requires a return
    DB->>DB: Recheck authority, owner, revision, review, flags and balances
    alt Stale or invalid
        DB-->>App: No approval
        App-->>VP: Review updated information
    else Eligible
        DB->>DB: Commit decision, expense, status and audit together
        DB-->>App: Approved
        App-->>VP: Internal Log
    end
```

## 1. Architecture · What communicates?

```mermaid
flowchart LR
    B[Member, Finance or admin browser] <-->|Forms and pages| D[Django application]
    D <-->|Financial records and history| P[(PostgreSQL)]
    D <-->|Authorized uploads and reads| R[(Private image files)]
    D -.->|Verified image bytes| A[On-device Apple Vision OCR]
    A -.->|Text lines| L[Local field rules]
    D -.->|Active categories| L
    L -.->|Draft and unreadable image positions| D
    D -.->|Recheck session, grants and review| P
    D -.->|Append final delivery or discard outcome| P
    D -.->|Optional CSV| X[Reporting tools]
```

Check against Django settings and actual service connections. Dashed flows are optional. Finance enters SFSS outcomes by hand. There is no payment connection.

## 2. Data flow diagram · Where does each amount come from?

```mermaid
flowchart TB
    M[Member] -->|Purchase, images or correction| S(1. Capture purchase)
    S -->|Request ID or validation errors| M
    S -->|Revision, requested amount and images| C[(Requests and evidence)]
    C -->|Current revision| V(2. Review and decide)
    F[Finance or VP] -->|Verification or VP decision| V
    K[(Budgets and funding sources)] -->|Limits and opening balances| V
    L -->|Prior approvals| V
    P -->|Final shortfalls| V
    V -->|Decision or correction reason| C
    V -->|Approved amount and actual fund| L[(Approved expenses)]
    L -->|Eligible expenses| G(3. Create payment group)
    F -->|Payee, expense IDs and method| G
    G -->|Draft and linked items| P[(Payment groups and events)]
    P -->|Items and approved totals| T(4. Reconcile payment)
    F -->|External outcome, total and allocations| T
    T -->|Status, actuals and reasons| P
    C -->|Requested amounts and decisions| H(5. Track and report)
    L -->|Approved amounts| H
    P -->|Final allocations and progress| H
    H -->|Own status and reasons| M
    H -->|Totals and exceptions| F
```

Follow a fictional purchase through forms, saved records and report queries. The stores are logical groups of information. A cheque requisition is created at step 3. Derive balances from limits, approvals and final allocations. Optional AI only supplies suggestions to step 2.

## 3. Entity relationship diagrams

### Implemented in 2A · PostgreSQL

The names below match database tables. The diagrams omit Django framework tables. [Database notes](DATABASE.md) cover enforcement and deferred checks.

```mermaid
erDiagram
    accounts_user ||--o{ ledger_rolegrant : holds
    accounts_user ||--o{ ledger_rolegrant : grants
    accounts_user |o--o{ ledger_rolegrant : revokes
    ledger_fundingsource ||--o{ ledger_eventbudget : defaults
    ledger_fundingsource {
        bigint id PK
        string term
        bigint opening_cents
    }
    ledger_eventbudget {
        bigint id PK
        bigint default_fund_id FK
        string term
        bigint limit_cents
    }
    ledger_category {
        bigint id PK
        string name UK
        boolean active
    }
```

### Implemented through 2B · Submissions and history

```mermaid
erDiagram
    accounts_user ||--o{ ledger_request : owns
    accounts_user ||--o{ ledger_revision : submits
    ledger_request ||--|{ ledger_revision : retains
    ledger_eventbudget ||--o{ ledger_revision : covers
    ledger_request |o--o{ ledger_receiptfile : scopes
    accounts_user |o--o{ ledger_receiptfile : stages
    ledger_receiptfile |o--o{ ledger_accesslog : identifies
    ledger_revision ||--|{ ledger_receiptimage : orders
    ledger_receiptfile ||--o{ ledger_receiptimage : supplies
    accounts_user ||--o{ ledger_auditevent : acts
    accounts_user ||--o{ ledger_accesslog : reads
    ledger_request |o--o{ ledger_auditevent : concerns
    ledger_request |o--o{ ledger_accesslog : identifies
    ledger_revision {
        bigint id PK
        bigint request_id FK
        bigint owner_id FK
        bigint event_id FK
        int number
        bigint requested_cents
        int image_count
    }
    ledger_receiptimage {
        bigint revision_id FK
        bigint file_id FK
        int position
    }
```

An image file belongs to either a staging member or a purchase. A successful download records a file ID. A denial records neither file nor request ID. Within a request, revision numbers are unique. Within a revision, each file and each position can occur once. A private file can appear again on a later revision of the same request. Audit targets outside requests use a type and ID without a polymorphic foreign key. Denied lookups have no request link.

### Implemented in 2A · Review and internal log

```mermaid
erDiagram
    accounts_user |o--o{ ledger_reviewflag : resolves
    ledger_revision ||--o{ ledger_reviewflag : raises
    ledger_revision ||--o{ ledger_review : receives
    ledger_category |o--o{ ledger_review : classifies
    accounts_user ||--o{ ledger_review : verifies
    ledger_review ||--o| ledger_decision : informs
    accounts_user ||--o{ ledger_decision : decides
    ledger_decision ||--o| ledger_approvedexpense : authorizes
    ledger_request ||--o| ledger_approvedexpense : produces
    ledger_fundingsource ||--o{ ledger_approvedexpense : charged
    ledger_review {
        bigint id PK
        bigint revision_id FK
        bigint verified_cents
    }
    ledger_decision {
        bigint id PK
        bigint review_id FK, UK
        string outcome
        bigint event_available_cents
        bigint fund_available_cents
    }
    ledger_approvedexpense {
        bigint id PK
        bigint request_id FK, UK
        bigint decision_id FK, UK
        bigint fund_id FK
        bigint approved_cents
    }
```

Event and fund snapshots are signed whole CAD cents. Negative balances represent overruns. Category and verified details are mandatory for completed verification. A return can instead identify unreadable evidence and explain the correction needed.

### Implemented in 2A · External payment records

```mermaid
erDiagram
    accounts_user ||--o{ ledger_paymentgroup : receives
    ledger_paymentgroup ||--|{ ledger_groupitem : contains
    ledger_approvedexpense ||--o{ ledger_groupitem : assigned
    ledger_paymentgroup ||--o{ ledger_paymentevent : records
    accounts_user ||--o{ ledger_paymentevent : reports
    ledger_paymentgroup {
        bigint id PK
        bigint payee_id FK
        string method
        string status
        string requisition_number UK
        bigint confirmed_total_cents
        timestamp completed_at
    }
    ledger_groupitem {
        bigint group_id FK
        bigint expense_id FK
        bigint actual_cents
        timestamp released_at
    }
```

A fork means many and a circle allows zero. Only one unreleased assignment is permitted per expense. Each group permits at most one closed event. Other event statuses may repeat. Closed groups keep their links. Cancelled groups preserve released items. The cheque requisition is a payment group with a cheque method. Amounts stay blank until known.

### Analysis attempts

Analysis attempts reference a revision and list the ordered image IDs. Drafts are transient.

```mermaid
erDiagram
    ledger_revision ||--o{ ledger_analysisattempt : scopes
    ledger_receiptimage }|..o{ ledger_analysisattempt : supplies
    accounts_user ||--o{ ledger_analysisattempt : requested
```

### Phase 06 · Read-only reports

```mermaid
flowchart LR
    Grant{Current Finance grant?} -->|No| Denied[Denied]
    Grant -->|Yes| Purchase[Approved or latest revision per request]
    Usage[finance_usage] -->|Approval and final actual| Purchase
    Usage --> Balances[finance_balances]
    Purchase --> Filter[Dates, status, event, category and charged fund]
    Filter --> Build[Render HTML or finish CSV in memory]
    Build --> Same{Original login and exact Finance grants still valid?}
    Same -->|No| Denied
    Same -->|Yes| Report[Current totals and monthly activity]
    Same -->|Yes| CSV[One safe CSV row per purchase]
    Report -->|Own| Member[Member tracking]
    Report -->|Others| Check[Recheck access to request or payment]
```

## 4. Sequence · How does Finance close a reduced payment?

```mermaid
sequenceDiagram
    participant F as Finance
    participant D as Django
    participant P as PostgreSQL
    F->>D: Select two approved expenses for one payee
    D->>P: Lock and check eligibility, save draft and items
    P-->>D: Draft with 130 CAD approved
    D-->>F: Show draft and required reference
    F->>D: Record submission and external milestones
    D->>P: Lock submission reference, recheck Finance grant, then timestamp and append event
    F->>D: Confirm 125 CAD, allocate 85 and 40, explain reduction
    D->>P: Lock actor and group, check latest event
    P->>P: Lock sorted events, sources and expenses, recheck grant and payee
    alt Evidence missing, reason conflicts with allocation or sum differs
        P-->>D: No closure or allocation changes
        F->>D: Choose hold if uncertain
        D->>P: Append reason and optional reported amount
        D-->>F: Show discrepancy for follow-up
    else Confirmed and balanced
        D->>P: Commit allocations, closure and audit together
        P-->>D: Confirm closure
        D-->>F: Show 125 paid and 5 released
    end
```

Compare with transaction boundaries and integration tests. A failed authorization stops before any change. Retrying a successful closure cannot pay or release anything again.

## 5. Request status · Who can move a claim?

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> ReadyForVP : Verify current evidence
    Submitted --> NeedsCorrection : Return with reason
    ReadyForVP --> NeedsCorrection : Return with reason
    NeedsCorrection --> Submitted : Owner submits new revision
    ReadyForVP --> Rejected : VP gives reason
    Rejected --> NeedsCorrection : VP reopens with reason
    ReadyForVP --> Approved : VP approves amount
    Approved --> [*]
```

A VP may verify and decide in one session. Keep both history entries. Opening a read-only status page never changes state. Test that a member cannot reopen a rejection.

## 6. Payment status · What did the payee actually receive?

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted : Record submission
    Draft --> Cancelled : Discard draft
    Submitted --> ChequeReceived : Finance receives cheque
    Submitted --> Closed : Confirm transfer or other method
    ChequeReceived --> Closed : Confirm handoff
    Submitted --> OnHold : Refusal or mismatch
    ChequeReceived --> OnHold : Evidence missing
    OnHold --> Submitted : Resume before cheque receipt or other method
    OnHold --> ChequeReceived : Verify receipt or resume received cheque
    OnHold --> Closed : Confirm final nonpayment
    OnHold --> Cancelled : Confirm stopped and unpaid
    Closed --> [*]
    Cancelled --> [*]
```

Closure requires reconciled item amounts. A final zero is a documented outcome. Cancellation instead releases unpaid items for regrouping. Derive each member-facing payment label from the item, never the group total. Test every allowed arrow and the forbidden shortcuts.

**Maintenance rule.** Update affected diagrams with the same change as the feature, verify the matching tests and record any remaining design-only paths in the review.

## 7. Pending private requests

```mermaid
sequenceDiagram
    Browser->>Django: Authenticated request
    Django->>PostgreSQL: Read original session and grant identities
    Django->>Django: Limit data, actions and navigation to original roles and ownership
    Note over Django,PostgreSQL: Later grants cannot expand this request
    opt Financial change
        Django->>PostgreSQL: Run guarded SQL inside transaction, wait for locks
    end
    Django->>PostgreSQL: Recheck login and grants before release or commit
    alt Invalidated access
        Django-->>Browser: Discard response or roll back change, deny access
    else Still authorized
        Django-->>Browser: Return private response or redirect after commit
    end
```

[Delivery checks](accounts/delivery.py) use the session row and role advisory lock. A write holding a grant row fails closed if an administrator already holds the exclusive lock. Waiting in reverse order could deadlock. Reports use the shared private view check, including administrator navigation. OCR checks Finance grants specifically. Access logs record authorized reads by the server, even if delivery is later blocked.
