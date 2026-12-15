# Phase 03 · Interface and design

Branch `codex/phase-03` starts at verified main `6fcea2b`. Keep this branch unmerged pending independent QA and Project HQ approval.

## Scope before implementation

Use the existing Django application and sessions. With debug off, serve only the named local stylesheet and script via fixed paths. Keep uploads outside the asset tree. No package, migration, new database grant, service or deployment change. Reuse the local sign-in, audited grant function and private storage. Keep account provisioning with the operator. Use authenticated read-only previews with fictional examples and fresh role checks. No financial endpoints or changes to [business rules](Milestone%200A%20-%20Requirements%20Assessment.md).

## Design review

Reviewed the BUS 362 report (especially pp. 21–36), slide walkthrough, original Figma prototype in presentation mode and instructor feedback locally. Keep the predictable member tracker, stable reference through correction, visible receipt version, manual verification beside evidence and drill-down from payee group to expense. The desktop spreadsheet queue has tiny columns and relies on row clicks. Use explicit links, a short queue and labelled rows at narrow widths. The original tracker assumes a cheque. Separate the decision and external outcome and explain both shortfalls. Only returned purchases allow edits. Rejection requires VP reopening.

Follow the instructor's reconciliation points. Show the Internal Log as the source for approved spending, a distinct draft requisition step, event limits and actual funding separately. No live exports, AI, university sign-in, institutional branding or email promises.

## Resume

Run `git status -sb`, `git log -5 --oneline` and `scripts/postgres status`. Next checkpoints are the portal shell, connected controls, preview screens and browser verification.
