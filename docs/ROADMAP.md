# Roadmap

What the project intends to do and not do. Written 2026-12-17, for the next 12 months; the plan
can change, and the changes are made in this file.

## Intends to do

- **Signed tags.** A release is a tag signed with the maintainer's SSH key, and nothing else
  (a library has no file to attest); how to check it: [VERIFY.md](VERIFY.md). The first signed
  tag is `v0.3.2`. Not done: tags signed by a second maintainer, and a signed commit history.
- **Move to an organization** with two owners, so that the project can go on without one person.
  Not done.
- **Keep dependencies watched.** Renovate is installed (2026-12-20) and watches the Actions, the
  Docker image and the `nim-bearssl-tls` tag. Not done: the vendored darkhttpd, and blocking a
  change that brings a vulnerable dependency (needs an SCA tool that fails the check).
- **Measure statement coverage** of the Nim code and set a target (80%). Not done.
- **Fuzz the Nim escaping and validation functions** (`escapeHelp`, `escapeLabelValue`,
  `isValidMetricName`); the HTTP request path is fuzzed already. Not done.
- **Check that the build is repeatable** (two builds of one source, same bytes). Not done.
- **arm64** in CI. The job `tests (arm64)` runs `nimble test` on `ubuntu-26.04-arm` (first run on `ubuntu-24.04-arm` on
  2026-12-20 in pull request 40: 6, 23 and 18 tests, all passed). The check is required by the
  branch rules since 2026-12-25. Not done: the sanitizers on arm64 (gcc's AddressSanitizer on that
  runner is not trusted).

## Does not intend to do

- Histograms, summaries, exemplars and OpenMetrics negotiation (see README "Status").
- A persistent metric registry, middleware or async framework integration.
- HTTP/2, ALPN or revocation checks in the TLS layer.
- Support for old releases: only the latest release gets fixes ([SECURITY.md](../SECURITY.md)).
- Before 1.0, a promise that the API does not change; each change is in [CHANGELOG.md](../CHANGELOG.md).
