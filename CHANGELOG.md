# Changelog

The versions are tags of this repository (`v0.3.1`, ...); the GitHub release of a version has the
same notes. Dates are the dates of the tagged commits.

No release so far fixed a vulnerability that had a CVE or a similar identifier.

## Unreleased

## 0.3.2 — 2026-12-20

No change in the library code: `src/` is the same as in 0.3.1. This version adds the release files
and is the first with a **signed tag**.

### Added

- Release files made by a workflow: the source archive, a CycloneDX SBOM, SHA-256 sums and signed
  build provenance (GitHub artifact attestations, SLSA Build L2). How to verify them:
  `docs/VERIFY.md`. Run once by hand for v0.3.1 on 2026-12-19 (files added to that release);
  v0.3.2 is the first release made by pushing a tag.
- The tag `v0.3.2` is signed with an SSH key (ED25519, `SHA256:lW4afK66UsIcTD4xXiwz2vutEsLvEYqYk+pTx+MuPHo`).
  Earlier tags are not signed and are not changed.
- A CI job (`release files are repeatable`) that builds the release files twice from one commit
  and compares the bytes.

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
