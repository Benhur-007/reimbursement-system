# Contributing to Reimburse

Reimburse is an independent reimbursement-system project for student organizations and small nonprofits. It currently uses fictional records and is intended for local evaluation.

## Start here

- Read the [requirements](Milestone%200A%20-%20Requirements%20Assessment.md), [architecture](Milestone%200B%20-%20Technical%20Architecture.md) and [demo walkthrough](docs/phase-07/README.md).
- Follow the [development setup](Milestone%200C.3%20-%20Foundation.md) and [verification guidance](docs/phase-07/verification.md).
- Use fictional data only. Do not include real receipt images, credentials, personal information or financial records in issues, screenshots, commits or pull requests.

## Ways to contribute

- Report reproducible bugs and usability problems with fictional examples.
- Improve setup instructions and platform compatibility.
- Improve accessibility, documentation, receipt recognition evaluation and regression coverage.

Open an issue to discuss substantial changes. For a bug report, include expected behavior, observed behavior, reproducible steps and the affected environment. For a pull request, describe the change and verification performed. Favor small, reviewable changes and preserve the documented business rules, access controls and financial integrity.

Run `scripts/check` on the configured local environment for application changes. Consider the relevant recovery and demo checks for changes affecting those workflows. Document tests that were not run.

Avoid publishing details of suspected security vulnerabilities in public issues. Contact the maintainer privately where possible; do not include confidential data.

Contributions to the project are provided under the [MIT license](LICENSE).
