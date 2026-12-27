# Security model

What a user can and cannot expect, what was assessed, and why the security requirements are
believed to be met. An explanation page. Written 2026-12-17 from 0.3.1. Where a claim has no
check behind it, the page says "not checked".

How to report a vulnerability: [SECURITY.md](../SECURITY.md).

## What you can expect

- **Plain HTTP by default, HTTPS when you give a certificate and a key.** With TLS the server
  speaks TLS 1.2 and 1.3 (BearSSL). Mutual TLS is on when you give a client CA. Plain HTTP to a
  TLS exporter is refused.
- **A path allow-list by construction.** The server serves one directory with `/metrics` and
  `/healthz`. It does not list directories and does not keep connections alive.
- **Checked metric text.** Metric and label names are checked, HELP and label values are
  escaped, so a value from a data source cannot break the line format (`strictNames`, on by
  default).
- **A failed collection does not change what is served.** The last good snapshot stays.

## What you cannot expect

- **No authentication or authorization without TLS.** With plain HTTP, and with HTTPS without a
  client CA, anyone who can reach the port can read every metric. Protect the port with the
  network (a network policy, a firewall, a bind address such as `127.0.0.1`).
  The default bind address is `0.0.0.0`.
- **No protection from a hostile collector.** The collector is your code and runs with the
  process's rights.
- **No protection from heavy load.** The server is one thread. Limits on connections and
  request rates are not set; this was not tested under attack.
- **No revocation checking, no ALPN, no per-path rules** in the TLS layer.
- **Private keys are read unencrypted** from a PEM file; keep the file readable only by the
  process.

## Attack surface

| Surface | Who can reach it | Controls |
|---|---|---|
| The listen port (HTTP or HTTPS) | Anyone with network access | Request parser of darkhttpd (fuzzed, see below); TLS layer; idle timeout; no keep-alive; no listing |
| The data directory | The process and local users | Written by the exporter only; permissions are the operator's |
| The TLS files | The process and local users | Read at start and again when changed; a bad file raises at start, and is ignored (old certificate kept) on reload |
| The collector callback | The application | Trusted code; its output goes through the builder checks |
| The build | Maintainer, CI | See [POLICIES.md](POLICIES.md): pinned actions, read-only tokens |

## Threats and what answers them

| Threat | Answer | Evidence |
|---|---|---|
| A crafted request breaks the server (memory fault, path traversal) | Request path of darkhttpd, run under AddressSanitizer and UBSan | `tests/fuzz/http_request_fuzz.c` on every pull request (5 min) and in the long run on CiNim through `tools/fuzz.py` (weekly, 3 h; first run on Buildbot 2026-12-21: 1 h, 90,138,942 executions, no crash; first weekly run on CiNim ended 2026-12-27: 3 h, about 353 million executions, no crash, told by the CiNim session, JUnit not read here; the corpus is kept by the runner; a second weekly run is not run yet); seeds include an encoded traversal; CodeQL on the C code. The target checks that no run crashes and that the status code is valid; it has no other invariant (weak form). |
| A value injects lines into the metrics text | Name checks and escaping | Tests in `tests/t_basic.nim`. The Nim functions are not fuzzed yet (roadmap). |
| An attacker reads metrics | TLS and mutual TLS, when the operator turns them on | TLS suite in `nimble test`; real Prometheus scrape over HTTPS in CI |
| A man in the middle | TLS 1.2 and 1.3 | Same tests: an untrusted server certificate is refused by the client |
| A memory or leak fault in the glue between Nim and C | Sanitizer run | `nimble sanitize` and a CI job; reports fail the run |
| Slow clients or many connections use up the server | Idle timeout (darkhttpd default 30 s) | Not tested under load |
| A bad certificate renewal takes the server down | Old certificate stays until a file changes again | Test of the renewal; the broken-pair case is in the README |
| A dependency or the build is changed by an attacker | Pinned versions and hashes, scanning | [POLICIES.md](POLICIES.md); Scorecard; releases are not signed yet (roadmap) |

Not assessed: side channels (the TLS code is BearSSL, which is written to be constant-time; the
project adds no cryptography), denial of service in depth, and the behaviour on 32-bit or
big-endian machines.

## Secure design principles

The design is small, and each principle is checked against it:

- **Economy of mechanism and limited attack surface:** two paths, one directory, no listing, no
  keep-alive, no dynamic content.
- **Fail-safe defaults:** names are checked unless the user turns it off; plain HTTP to a TLS
  port is refused; a failed refresh keeps the old snapshot.
- **Least privilege:** the intended way to run is as an unprivileged user on a port above 1024
  (README). The library does not need more.
- **Complete mediation:** every request goes through the same parser and the same file lookup.
- **Open design:** the code and this page are public.
- **Input validation:** requests by the parser (fuzzed); metric text by the builder.
- **Separation of privilege and least common mechanism:** not applicable to a library of this
  size; the operator separates them (network policy, user, file permissions).

## Assurance case

Claim: *a promlite exporter, run as described in the README, does not give an attacker more than
reading the metrics, unless the operator opened more.*

| Sub-claim | Argument | Evidence | Gap |
|---|---|---|---|
| The server cannot be made to read or write other files | It serves one directory; darkhttpd resolves paths and refuses `..` | Fuzz target and seed `traversal-encoded`; sanitizers | The fuzz target has no check that a response never holds a file outside the directory |
| The server does not fall over on malformed input | The parser is fuzzed under sanitizers on every pull request | CI job `fuzz / tools/fuzz.py` (both sanitizers); long run on CiNim | The corpus stays on the runner (a copy of the Buildbot corpus is in the owner's S3); new inputs reach the repository only by a pull request |
| What is sent over TLS is protected | BearSSL, TLS 1.2 and 1.3, no OpenSSL | TLS tests, real Prometheus scrape | BearSSL itself is not audited here |
| The metrics text is well-formed whatever the data | Name checks and escaping | Unit tests | Not fuzzed |
| The code that ships is the code in the repository | Pinned actions and dependencies; protected `main` | Scorecard, branch protection | Releases are not signed; the build is not shown to be repeatable |

This case is a statement of the author, reviewed by nobody else. It lists its gaps on purpose.
