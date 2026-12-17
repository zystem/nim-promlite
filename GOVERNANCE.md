# Governance and roles

How `promlite` is run. This is an explanation page; the rules for a change are in
[CONTRIBUTING.md](CONTRIBUTING.md), the policies in [docs/POLICIES.md](docs/POLICIES.md).
Written 2026-12-17.

## How decisions are made

- The project is small. The maintainer decides what goes in, what is released and when.
- A change is proposed in a public pull request or issue. It is merged when the required checks
  of `main` pass (see CONTRIBUTING.md). Review by a second person is by convention, not enforced:
  there is one active author, so GitHub does not require an approval.
- A disagreement is settled in the pull request or issue, in public. If it is not settled, the
  maintainer decides and writes the reason there.
- Releases follow the version in `promlite.nimble` and are listed in [CHANGELOG.md](CHANGELOG.md).
  The direction of the project is in [docs/ROADMAP.md](docs/ROADMAP.md).

## Roles

| Role | Who | What they do |
|---|---|---|
| Maintainer | `zystem` (Andrii Zahriadskyi) | Owns the repository and its settings, merges, makes releases, answers vulnerability reports ([SECURITY.md](SECURITY.md)). |
| Collaborator | `Juliesergienko`, invited with the *write* permission on 2026-12-17 (access starts when the invitation is accepted) | Opens branches and pull requests, triages issues, may review and merge a pull request whose checks pass. No access to the repository settings, branch protection or secrets (a personal repository on GitHub has no higher role). |
| Contributor | Anyone | Reports issues, sends pull requests (see CONTRIBUTING.md). Has no access to the repository. |

## Who has access to sensitive resources

Sensitive resources are the repository settings, the branch protection of `main`, the release
tags and the private vulnerability reports. On 2026-12-17:

- `zystem`: owner, all of them.
- `Juliesergienko`: write access to the code; no settings, no branch protection, no private
  vulnerability reports.
- The project has no secrets and no deployment credentials (see POLICIES.md, "Secrets").

This list is changed in the same pull request as any change of access.

## Continuity

The repository is a personal one, so only its owner can change its settings. If the maintainer
cannot continue, the second person can keep the code moving (branches, pull requests) but cannot
change the branch protection or make a release by themselves. This is **not** a full answer to
the OpenSSF criterion on continuity; closing the gap needs the repository to move to an
organization with two owners. It is listed in the [roadmap](docs/ROADMAP.md).

## Giving access

A new collaborator is added by the owner, with the lowest permission that does the work, and only
after the owner has looked at their earlier contributions. Access above *write* is not given in a
personal repository. Details: POLICIES.md, "Access".
