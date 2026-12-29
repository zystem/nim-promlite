# Policies

The rules the maintainers follow. A reference page. Written 2026-12-17. Where a rule is not yet
enforced by a tool, the page says so.

## Access

- Access to the repository is given by the owner, with the lowest permission that does the work.
  In a personal repository it is *write* at most.
- Before giving access the owner reads the person's earlier contributions (issues, pull
  requests) and asks them to turn on two-factor authentication (GitHub requires it for
  contributors on github.com).
- A person who has not used their access for a year, or who asks, is removed.
- The list of who has access is in [GOVERNANCE.md](../GOVERNANCE.md), and changes with it.

## Secrets

- The repository and its workflows use no secrets. A new secret needs a reason in the pull
  request.
- If one is needed: a GitHub encrypted secret for the job that needs it, never in a command-line
  argument, never printed, never in a file of the repository.
- GitHub secret scanning and push protection are on. A secret that leaks is revoked first, then
  removed from use; history is not rewritten as a cure.
- The TLS private keys in the tests are made by `openssl` in a temporary directory and removed
  afterwards.

## Dependencies

- **Selection.** A dependency is added only when the code cannot do without it. Today: Nim,
  [nim-bearssl-tls](https://github.com/zystem/nim-bearssl-tls) (same author) and the vendored
  darkhttpd. The licence must allow MIT distribution (see THIRD_PARTY_LICENSES).
- **How they are obtained.** `nimble`, pinned to a tag in `promlite.nimble`
  (`nim-bearssl-tls#v0.1.3`). GitHub Actions are pinned by commit hash. Docker images in tests are
  pinned by digest.
- **Vendored code.** `src/promlite/vendor/darkhttpd.c` is darkhttpd 1.17 (`darkhttpd/1.17.from.git`
  in its version string), changed to call the TLS hooks. A change to it is made in its own pull
  request, with the upstream version it is taken from named in the message.
- **Tracking.** Renovate (the app was installed on 2026-12-20) opens pull requests for the
  GitHub Actions, the Docker image of the fuzz build and, through a custom rule in
  `renovate.json`, the `nim-bearssl-tls` tag in `promlite.nimble` (Renovate has no manager for
  nimble). The rule works: on 2026-12-20 the Dependency Dashboard listed the tag and Renovate opened a pull request for it. It does not watch the
  vendored darkhttpd, so the maintainer looks at its upstream releases before each release. A
  Renovate pull request is a normal pull request: the required checks of `main` must pass.
  Renovate does not block a change that has a vulnerable dependency. The config extends the shared preset `github>zystem/renovatebot:nim` (set 2026-12-24) and opens pull requests at once, with no schedule of its own (the self-hosted Renovate runs hourly; the Monday window was removed 2026-12-29, when the BearSSL release was done).
- **Findings in dependencies (SCA).** Critical and high findings: fixed or answered in a
  published note within 14 days (the same time as the first answer in SECURITY.md); medium and
  low: in the next release. A release is not made with a known open critical or high finding
  that affects the library. A finding that does not affect the library is recorded in the
  release notes (there is no VEX file; one will be made when there is a first case).
- **Malicious packages.** Dependencies are few, pinned and read by the maintainer when they
  change. No tool evaluates them automatically yet.

## Static analysis (SAST)

- CodeQL runs on the C code on every pull request and each week, and its check is required.
- nim-analyzer (the owner's analyser of Nim code, 13 rules) runs on `src/promlite.nim` on every
  pull request and on `main` (`nim_analyzer.yml`, the shared workflow of zystem/ci); the result
  is SARIF in code scanning and JUnit XML as an artifact. A finding is mended in the code: no rule,
  file or level is switched off. Not analysed: the build with `-d:promliteNoTls`, `tests/` and
  `tools/`. Its first run on 2026-12-27 by hand found two `empty-except` in `tlsglue.nim`
  (mended); the run in GitHub Actions is not run yet.
- An alert of high or critical severity is fixed within 14 days; others in the next release. An
  alert that is dismissed gets its reason in the dismissal.
- A release is not made with an open high or critical alert.

## Code style

The Nim code follows the [Nim style guide (NEP-1)](https://nim-lang.org/docs/nep1.html) and
`.editorconfig`. The compiler warns on 38 kinds of problem and the warnings are errors
(`nim.cfg`). Style is enforced by the compiler: `styleCheck:error` in `nim.cfg` makes an
identifier that breaks NEP-1 an error in every build, so every required test job checks it
(added 2026-12-25; it found one: `passC` instead of `passc`). The compiler checks the names of
identifiers only; layout and line length are the reviewer's and `.editorconfig`'s.

## Changes

- Every change goes through a pull request and passes the required checks of `main`.
- New or changed behaviour comes with a test; a fixed bug comes with a test that failed first.
- A change that is a vulnerability fix is made in a private advisory first, if the report asks
  for it, and named in the release notes after.
