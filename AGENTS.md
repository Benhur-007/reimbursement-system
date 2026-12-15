# Development instructions

- Work within the checkpoint the project owner authorizes. Read the requirements and architecture linked from README.md before changing behaviour. Explain decisions in plain language and leave a hands-on exercise for the learner.
- Keep the Django application small. Use server-side permissions and ownership checks. Only an authorized administrator grants Finance roles. Keep human decisions independent of AI availability.
- Preserve prior evidence and review history. Keep amounts in integer CAD cents. Reconcile individual payments to the group total. Protect approval and settlement against retries and simultaneous actions.
- Use fictional data only. Keep course references untouched and local. Never commit credentials, virtual environments, receipt files, exports or database copies. Check the staged file list and diff before each commit.
- Use a short branch per change, small commits and independent review before merging. Update affected diagrams and business rules in the same change.
- Once application tooling exists, run Ruff, Django tests on a disposable PostgreSQL database and relevant Playwright journeys. Test denied access, failed saves and financial totals. Use simulated AI responses. Verify the riskiest workflow manually and report any checks skipped.
- Document proposed dependencies and system changes before adding them. Keep optional learning tools out of runtime requirements.
- Follow the [design and usability standard](INTERFACE.md#design-and-usability-standard) in every phase. Deliver polished, functional screens and fix evident usability issues within the current scope.
