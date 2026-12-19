# Roadmap

What the project intends to do and not do. Written 2026-12-17, for the next 12 months; the plan
can change, and the changes are made in this file.

## Intends to do

- **Signed releases.** Done and run once by hand for v0.3.1 (2026-12-19; not yet from a pushed tag): the source archive and an SBOM, with
  signed build provenance (GitHub artifact attestations) and the verify page
  [VERIFY.md](VERIFY.md). Not done: **signed tags** (needs the maintainer's key) and a
  provenance of SLSA Build L3 (a reusable workflow that the project's own steps cannot change).
- **Move to an organization** with two owners, so that the project can go on without one person.
  Not done.
- **Keep dependencies watched.** A dependency-update tool on the repository (Renovate is
  configured in `renovate.json`; the app is not installed yet). Not done.
- **Measure statement coverage** of the Nim code and set a target (80%). Not done.
- **Fuzz the Nim escaping and validation functions** (`escapeHelp`, `escapeLabelValue`,
  `isValidMetricName`); the HTTP request path is fuzzed already. Not done.
- **Check that the build is repeatable** (two builds of one source, same bytes). Not done.
- **arm64** in CI. Not run.

## Does not intend to do

- Histograms, summaries, exemplars and OpenMetrics negotiation (see README "Status").
- A persistent metric registry, middleware or async framework integration.
- HTTP/2, ALPN or revocation checks in the TLS layer.
- Support for old releases: only the latest release gets fixes ([SECURITY.md](../SECURITY.md)).
- Before 1.0, a promise that the API does not change; each change is in [CHANGELOG.md](../CHANGELOG.md).
