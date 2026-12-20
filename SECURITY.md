# Security policy

## Supported versions

Only the latest release gets fixes (0.3.x at the time of writing). Older releases get none; update
to the latest one.

## Report a vulnerability

Do not open a public issue. Use GitHub's private report: on the repository page open the
**Security** tab, then **Report a vulnerability**
(<https://github.com/zystem/nim-promlite/security/advisories/new>). Only the maintainer and you
can see it.

Please say: the version (a release tag or a commit), what you did, what happened, and what you
expected. A short test program or a request that shows it helps most.

## What to expect

- The first answer comes within 14 days. It says whether the report is accepted as a
  vulnerability, and what happens next.
- A fix goes into a new release. The release notes (GitHub release and `CHANGELOG.md`) name the
  vulnerability, and give its CVE when one was assigned.
- Please keep the report private until the fixed release is out. Credit goes to the reporter
  unless asked otherwise.

## Scope

`promlite` is a library for small exporters: the HTTP server (a vendored copy of darkhttpd), the
optional TLS layer (`nim-bearssl-tls`, BearSSL) and the metrics builder. A fault in a dependency
is reported to that project too.

What a user can and cannot expect, the attack surface and the threats that were looked at:
[docs/SECURITY-MODEL.md](docs/SECURITY-MODEL.md).

## Check a release

A release is a tag signed with the maintainer's SSH key (ED25519,
`SHA256:lW4afK66UsIcTD4xXiwz2vutEsLvEYqYk+pTx+MuPHo`), starting with `v0.3.2` (`v0.3.2` and `v0.3.3` checked on 2026-12-20; the output is in
[docs/VERIFY.md](docs/VERIFY.md)). Earlier tags are not signed. How to check a tag: [docs/VERIFY.md](docs/VERIFY.md).
