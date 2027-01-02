# Changelog

The versions are tags of this repository (`v0.3.1`, ...); the GitHub release of a version has the
same notes. Dates are the dates of the tagged commits.

No release so far fixed a vulnerability that had a CVE or a similar identifier.

## Unreleased

### Changed
- CI gets Nim only from `zystem/nim-pkg` (no more nim-lang.org through `setup-nim-action`, and no
  `tools/install_nim_arm64.py` from `zystem/Nim`). The test matrix (2.2.12, 2.4.2) runs in the
  `nim-upstream` images pinned by digest; the other jobs and arm64 install Nim 2.4.4 with
  `tools/install_nim.py` (the deb, its SHA-256 in `tools/nim_packages.json`, `gh attestation
  verify`). Checked by hand on amd64 on 2027-01-02: the script installs 2.4.4 and the attestation
  verifies; a wrong SHA-256 is refused; `nimble test` passes in the 2.2.12 image (6, 23, 3 and 18
  tests). Not run: on arm64, and the jobs on GitHub's runners (this change's own CI is the first
  run). Renovate does not update these pins (the SHA-256 is of a nim-pkg release).

### Added
- `nimble coverage` (`tools/coverage.py`, CI job `coverage`): line coverage of the tests with gcov.
  The run fails below 80% of the Nim lines (checked: it fails with `--min 95`). Run on GitHub's
  runner (Nim 2.4.4, gcc 15, `main` at 5f701b2, 2027-01-01): the Nim code (`src/promlite.nim`,
  `tlsglue.nim`) 482 of 553 lines, 87.2%; the vendored darkhttpd 586 of 1306 lines, 44.9% (not in
  the threshold; it was 645 of 1488, 43.3%, before the C core got `-O2` and its hardening flags).
  Not run: on arm64. It is not a required check yet.
- `nimble repeatable` (`tools/repeatable.py`, CI job `repeatable build`): `examples/basic.nim` is
  built three times (empty caches, another folder) and the SHA-256 of the files must be equal.
  Run 2026-12-31 locally and on GitHub's runner: equal. Not run: arm64, other compilers.
- `nimble hardening` (`tools/hardening_check.py`, CI job `hardening flags`): the vendored C core
  is built with `-D_FORTIFY_SOURCE=2 -fstack-protector-strong -fstack-clash-protection -Wformat
  -Wformat-security` of its own (`vendoredCFlags` in `src/promlite.nim`; `-O2` too, which fortify
  needs), no longer only where the distribution's gcc has them on. The check builds with those
  defaults off and reads the compile command and the program's imports; without the flags it fails
  (checked on 2026-12-31). Run locally (gcc 13.3): `nimble test`, `nimble sanitize` and
  `nimble coverage` pass (the vendored C lines are 585 of 1307, 44.8%, now). Not run: on arm64, on
  another C compiler.
- `tests/t_tlsglue.nim` tests `bestEffortFailureCount` over a socket pair: a close_notify that the
  peer takes is not counted; a close_notify and an alert that the socket refuses (the peer is
  gone) are. With the counter switched off the two last tests fail (checked by hand). It is run by
  `nimble test`, in the TLS build only. Not run: under the sanitizers (`nimble sanitize`).

## 0.3.4 — 2026-12-29

**Install this version, not 0.3.0 to 0.3.3: those four install an empty package through nimble**
(see Fixed). The change in `src/` is small: the TLS glue counts an alert or close_notify that the
socket would not take, instead of discarding it. The tag is signed, as before, with no files
(how to check it: `docs/VERIFY.md`). Checked 2026-12-29 after the tag was pushed: `git tag -v`
with `docs/allowed_signers` says a good signature (owner's key); `release.yml` passed; `nimble
install` of the tag into a clean NIMBLE_DIR installs `promlite.nim`, `promlite/tlsglue.nim` and
`promlite/vendor/`, and a program with `import promlite` builds and runs. Not run: the second
maintainer's key on a tag.

### Added
- A second release signer: the key of the second maintainer (`SHA256:CJ6sDaGpNVxXxgfEprcfe2dzmDGtEaJmmhc2vsnVSgU`) is a line of `docs/allowed_signers`, so
  that she can make a release when the owner cannot. The line has `namespaces="git"` (the key is accepted for git signatures only).
  Not run: no tag is signed with it yet.
- `.github/workflows/release.yml` and `docs/allowed_signers`: on a pushed tag `vX.Y.Z` the shared
  workflow of zystem/ci checks that the tag is annotated, signed with the key in
  `docs/allowed_signers` and on `main`, then makes a GitHub release with the CHANGELOG notes and no
  files. Not run: the first real run is the next tag.
- CI on arm64: the job `tests (arm64)` runs `nimble test` on `ubuntu-26.04-arm` with Nim 2.4.0 from
  `tools/install_nim_arm64.py` (nim-lang.org has no arm64 binary). It is not a required check yet.
- The Developer Certificate of Origin: `DCO.md`, and the workflow `dco.yml` (the shared workflow of
  zystem/ci) that fails a pull request with a commit that has no `Signed-off-by:` line.

- nim-analyzer on every pull request and on `main`: `.github/workflows/nim_analyzer.yml` (the shared
  workflow of zystem/ci v0.1.3) and `tools/analyzer_deps.py`, which fetches `nim-bearssl-tls` at the
  tag of `promlite.nimble`, and `nim-bearssl` and its C sources at the commits they name. Run by
  hand 2026-12-27 with the same image: 14 checks, no finding after the fix below. Not run in
  GitHub Actions yet; it is not a required check yet.

### Fixed
- **Install through nimble.** `promlite.nimble` had `installFiles` naming `LICENSE` and
  `THIRD_PARTY_LICENSES` (in 0.3.0 and 0.3.1: `COPYING`), which nimble looks for inside `src/`.
  They are in the repository root, so nimble printed "Missing file" and installed an **empty
  package** (only `promlite.nimble` and `nimblemeta.json`): `import promlite` failed in every
  program that required `0.3.0` to `0.3.3`. Found by the imagepin session on 2026-12-28 (its
  Renovate PR from 0.2.0 to 0.3.3). `installFiles` is removed; the licence files stay in the
  repository and in the tag, and are not copied into the installed package. The new test
  `nimble installcheck` (tools/install_check.py, CI job `install through nimble`) installs the
  repository into a clean NIMBLE_DIR and builds a program that imports it; it failed on the old
  file and passes now. The fix reaches users with the next tag (not made).
- `tlsglue.nim`: the two `except CatchableError: discard` (an alert or close_notify that the socket
  would not take) count the failure (`bestEffortFailureCount`) instead of discarding it; no
  exception leaves a C callback, as before.

### Removed
- The weekly ClusterFuzzLite run on GitHub (`cflite_batch.yml`, `.clusterfuzzlite/`, `tools/cflite_build.py`):
  the long fuzz run goes through `tools/fuzz.py` on a runner of the owner, not on GitHub. First run on
  Buildbot 2026-12-21: 3,602 s of 3,600, 90,138,942 executions, 1 target, no crash, 240 corpus
  files (JUnit read). Buildbot was shut down on 2026-12-27; the weekly run (trigger
  `fuzz-nim-promlite-weekly`, 10,800 s) is on CiNim now. Its first run ended 2026-12-27 11:09 UTC:
  10,801.5 s, about 353 million executions, no crash, corpus 240 files restored and 244 saved (told
  by the CiNim session; the JUnit file was not read here). The weekday and the hour of the schedule
  are not checked here; a second weekly run is not run yet.

### Changed
- `renovate.json` has no `schedule` any more: Renovate opens its pull requests at once (it was Mondays before 6:00 UTC, copied from a template without a reason). The self-hosted Renovate runs hourly. Not run: the config was not checked with `renovate-config-validator`.
- Style is enforced by the compiler: `styleCheck:error` in `nim.cfg` (NEP-1 names are an error in
  every build). It found `{.passC: ...}` in `src/promlite.nim`, which is `{.passc: ...}` now.
  `nimble test` passes (6, 23 and 18 tests).
- `tests (arm64)` is a required check of `main` (set 2026-12-25 after four green runs).
- `renovate.json` extends the shared Nim preset `github>zystem/renovatebot:nim` (the Nim version, the packages of the `.nimble` file, the runner label kept) and runs on Mondays before 6:00 UTC. Our own rule for the `nim-bearssl-tls` tag in `promlite.nimble` stays. Not run: the self-hosted Renovate has not seen this repository yet.
- Scorecard, the short fuzz run of a pull request (`fuzz_pr.yml`, was `cflite_pr.yml`) and the
  DCO check call the shared workflows of zystem/ci v0.1.1, pinned by commit hash. The job names
  of the fuzz run are now one: `fuzz / tools/fuzz.py` (both sanitizers; were `fuzz (address)` and
  `fuzz (undefined)`). The Scorecard run no longer keeps the JSON file of all checks as an artifact.
- Fuzzing has one entry point, `tools/fuzz.py` (`--seconds`, `--corpus`, `--crashes`, `--junit`):
  it builds the targets with clang and libFuzzer, replays the corpus and the saved crashes, fuzzes,
  merges the corpus and writes a JUnit file. The pull request job calls it (it was the
  ClusterFuzzLite action); the long run is on a runner of the owner (CiNim).
  `--cache DIR` (optional) keeps the built targets between runs; the corpus is never kept there.

## 0.3.3 — 2026-12-20

No change in the library code: `src/` is the same as in 0.3.2. The release is a signed tag, as
before, with no files (how to check it: `docs/VERIFY.md`; checked on 2026-12-20, `git tag -v` says a good signature).

### Changed
- The dependency `nim-bearssl-tls` is `v0.3.23` (was `v0.1.3`). Its changelog lists no API change
  that promlite uses; two behaviours changed: a private key that does not belong to the first
  certificate of the chain is refused when the identity is set, and an empty input of
  `parsePeerCert` is not `authenticated`. The tests of promlite (TLS, mutual TLS, reload, the
  sanitizer run) pass with it on Nim 2.2.12 and 2.4.0.
- The CI jobs run on `ubuntu-26.04` (was `24.04`).

## 0.3.2 — 2026-12-20

No change in the library code: `src/` is the same as in 0.3.1. This version is the first with a
**signed tag**: the release is the tag, signed with an SSH key (ED25519,
`SHA256:lW4afK66UsIcTD4xXiwz2vutEsLvEYqYk+pTx+MuPHo`); how to check it: `docs/VERIFY.md`. Earlier
tags are not signed and are not changed. A release has no files: no archive, SBOM or attestation
(a library is used from source). The files that were added once to `v0.3.1` stay there.

### Changed
- The workflow and the tool that made release files are removed; they were in the repository for
  a few days and made files for `v0.3.1` only.

## 0.3.1 — 2026-12-14

### Fixed
- **Refresh thread lifetime.** With `refreshIntervalSeconds > 0` the `Thread` object of the
  refresh loop went out of scope while the thread ran (AddressSanitizer: stack-use-after-scope). It
  lives as long as `start` now. The fault is in 0.2.0 and 0.3.0.
- **Stop on SIGTERM when idle.** An exporter with no open connection left only after the next
  request (in Kubernetes: a wait for the grace period, then SIGKILL). The stop signal now wakes the
  server at once.
- **TLS state at exit.** The thread variables of the TLS layer are released when the HTTP thread
  ends.

## 0.3.0 — 2026-12-14

### Added
- **TLS.** `newExporter` takes `tlsCertFile` and `tlsKeyFile` (PEM) and serves HTTPS on the same
  port, TLS 1.2 and 1.3, by [nim-bearssl-tls](https://github.com/zystem/nim-bearssl-tls) (no OpenSSL).
- **Mutual TLS** with `tlsClientCaFile`.
- **Certificate renewal without a restart:** changed files are picked up for new connections
  (checked at most once a second); a failed reload keeps the old certificate.
- `-d:promliteNoTls` leaves TLS and its dependency out.

### Changed
- New dependency `nim-bearssl-tls#v0.1.3`; Nim 2.2.12 or later is required (was 2.0.0).

### Not done
ALPN (HTTP/1.1 only), certificate revocation checks.

## 0.2.0 — 2026-06-30

### Changed
- Metrics are served from disk by a vendored copy of darkhttpd; the earlier own HTTP server and
  gzip modules were removed.

## 0.1.0 — 2026-06-30

First tagged version, with the MIT license.
