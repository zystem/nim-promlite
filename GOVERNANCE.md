# Governance and roles

How `promlite` is run. This is an explanation page; the rules for a change are in
[CONTRIBUTING.md](CONTRIBUTING.md), the policies in [docs/POLICIES.md](docs/POLICIES.md).
Written 2026-12-17; changed 2026-12-20.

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
| Collaborator | `Juliesergienko`, the second maintainer, with the *write* permission (invited 2026-12-17; the invitation was accepted: GitHub lists her as a collaborator with `push`, checked 2026-12-20) | Opens branches and pull requests, triages issues, may review and merge a pull request whose checks pass. No access to the repository settings, branch protection or secrets (a personal repository on GitHub has no higher role). |
| Contributor | Anyone | Reports issues, sends pull requests (see CONTRIBUTING.md). Has no access to the repository. |

## Who has access to sensitive resources

Sensitive resources are the repository settings, the branch protection of `main`, the release
tags and the private vulnerability reports. On 2026-12-17:

- `zystem`: owner, all of them.
- `Juliesergienko`: write access to the code; no settings, no branch protection, no private
  vulnerability reports.
- The project has no secrets and no deployment credentials (see POLICIES.md, "Secrets").

This list is changed in the same pull request as any change of access.

## If one maintainer cannot go on

The project must be able to open and close issues, accept changes and release a version within a
week of the loss of either maintainer. What each task needs, and who can do it:

| Task | What it needs | Who can do it |
|---|---|---|
| open and close issues, label and answer | write access | either |
| review and merge a pull request | write access; the required checks of `main` pass | either |
| make a release | write access to push a tag; a tag signed with the key of whoever makes it ([docs/VERIFY.md](docs/VERIFY.md)); there are no release files and no secret | either (the second maintainer's key is in `docs/allowed_signers`; not run: no tag signed with it yet) |
| update the dependencies | write access; look at the upstream releases before each release ([docs/POLICIES.md](docs/POLICIES.md)) | either |
| change the settings of the repository, the branch protection, the security settings, give or take access | admin | the owner only (a personal repository has no role between write and owner) |
| read private vulnerability reports | admin or security manager | the owner only; see [SECURITY.md](SECURITY.md) |
| edit the OpenSSF badge entry | the owner's account on bestpractices.dev | the owner only |

Nothing else is needed: the CI keeps no secret that a person could lose, the project has no
domain name, and the licence (MIT) lets anyone who has the repository carry on.

If the **owner** cannot go on, the second maintainer carries on with write access as above.
Taking over the settings, the vulnerability reports and the badge entry needs the repository to
be transferred or the owner's account handed over. Moving the project to an organization with
two owners removes this single point; it is in the [roadmap](docs/ROADMAP.md).

## Giving access

A new collaborator is added by the owner, with the lowest permission that does the work, and only
after the owner has looked at their earlier contributions. Access above *write* is not given in a
personal repository. Details: POLICIES.md, "Access".
