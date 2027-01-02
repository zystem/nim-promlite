# Contributing

Thank you for helping. `promlite` is a small library; changes are made through GitHub.

## Report a bug or ask for a feature

Open an [issue](https://github.com/zystem/nim-promlite/issues/new/choose). For a bug, give the
`promlite` version, the Nim version, what you did, what happened and what you expected. For a
vulnerability, do not open an issue: see [SECURITY.md](SECURITY.md).

## Change the code

1. Fork the repository and make a branch from `main`.
2. Make the change and run `nimble test` (see "Tests" in the [README](README.md)).
3. Open a pull request against `main`. Say what changed and what you ran.

## What a change needs

- **Sign-off (DCO).** Every commit carries a `Signed-off-by: Name <email>` line (`git commit -s`),
  which says that you have the right to submit the work under the license of the project, as in
  [DCO.md](DCO.md). The workflow `dco.yml` checks every commit of a pull request (bots are exempt);
  a commit without the line fails it.
- **Tests.** New or changed behaviour comes with a test in `tests/` in the same pull request (the
  policy of the project: major new functionality is added with an automated test). A fixed bug
  comes with a test that failed before the fix.
- **Checks pass.** The pull request must pass the required checks of `main`: tests on Nim 2.2.12
  and 2.4.2, tests built with `-d:promliteNoTls`, the run under AddressSanitizer, LeakSanitizer
  and UBSan (`nimble sanitize`), and the scrape with a real Prometheus (`nimble prometheus`).
  Test results are JUnit XML, read by `tools/check_junit.nim`.
- **Nim comes from `zystem/nim-pkg`, and from nowhere else** (no nim-lang.org, no `choosenim`, no
  Nim of the distribution). The test matrix (2.2.12 and 2.4.2, the versions the library supports)
  runs in the `ghcr.io/zystem/nim-upstream` images pinned by digest in `.github/workflows/ci.yml`. The other jobs
  install the one Nim version of the project (`default` in `tools/nim_packages.json`) with
  `tools/install_nim.py`: the deb of the nim-pkg release, its SHA-256 pinned in that file, then
  `gh attestation verify`. To change that version, change `default` and the file's SHA-256 from the
  `SHA256SUMS` of the new release.
- **Documentation.** A new setting, flag, error or behaviour gets its line in the README in the
  same pull request, and the README must not claim what the code does not do. Say what was run
  and what was not.
- **Scripts.** Helper scripts are written in Python or Nim, not in shell.
- **No new warnings.** The code builds without warnings from the Nim compiler. The vendored C code
  in `src/promlite/vendor/` is built with the sanitizers in CI.
- **Style.** Nim code follows the [Nim style guide (NEP-1)](https://nim-lang.org/docs/nep1.html) and `.editorconfig`; C code follows the style of the file around the change. A tool does not check it yet: a reviewer asks for it.

## More

How the project is run: [GOVERNANCE.md](GOVERNANCE.md). Rules for access, secrets, dependencies and
static analysis: [docs/POLICIES.md](docs/POLICIES.md).

## License

By contributing you agree that your change is released under the license of the project (MIT; the
vendored darkhttpd code under ISC, see [THIRD_PARTY_LICENSES](THIRD_PARTY_LICENSES)).

## Conduct

See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
