# Verify a release

How to check that a release file of `promlite` is the one the project built, and from which
commit. A how-to page. Written 2026-12-17.

**Status: run once, on 2026-12-19, for release v0.3.1.** The release workflow made the files
(run 50510023613, started by hand with `workflow_dispatch`, all steps green), and the commands
below were run on the downloaded files with `gh` on Linux. What was **not** run: a release made
by pushing a tag (the push trigger has not been used yet), a check on macOS or Windows, and a
check by someone other than the maintainer. In this run the workflow ran from `main`
(`2a1fb59e…`), not from the tag commit (`c4fc6118…`): the archive is of the tag, the attestation
names the workflow commit.

## What a release holds

Each release on <https://github.com/zystem/nim-promlite/releases> has these files (from the first
release made by the workflow):

| File | What it is |
|---|---|
| `promlite-VERSION.tar.gz` | The source of the tag (`git archive`), gzip with a fixed time stamp: the same commit gives the same bytes |
| `promlite-VERSION.sbom.cdx.json` | Software bill of materials (CycloneDX 1.5): nim, nim-bearssl-tls (pinned tag) and the vendored darkhttpd |
| `SHA256SUMS` | SHA-256 of the archive and the SBOM |
| `promlite-VERSION.tar.gz.intoto.jsonl` | Signed build provenance (GitHub artifact attestation, in-toto) |
| `promlite-VERSION.tar.gz.sbom.intoto.jsonl` | Signed attestation of the SBOM |

The provenance is **SLSA Build L2**: GitHub signs it with its own key (Sigstore), and says which
workflow, which commit and which runner made the file. It is not L3: the build steps and the
signing steps are in one workflow file that the maintainer can change.

## Check the integrity (the file is not damaged)

```bash
sha256sum --check --ignore-missing SHA256SUMS
```

Prints `promlite-VERSION.tar.gz: OK` (in the language of your system; it printed `Гаразд` in the
run of 2026-12-19) for each file you downloaded. The two lines it checks for v0.3.1:

```
273ae8e3e07332c774b708ffd9f6f12ff01d79542ab847faf08fb47d21ddcaf0  promlite-0.3.1.tar.gz
eb51f9e29b88b99398d7ee0cf2ad3722dfc29917f06152627a9ecaeb95711431  promlite-0.3.1.sbom.cdx.json
```

## Check who made it (the file is the one the project built)

You need the [GitHub CLI](https://cli.github.com/) (`gh`), version 2.49 or later.

```bash
gh attestation verify promlite-VERSION.tar.gz --repo zystem/nim-promlite
```

On success `gh` exits with code 0. Any other result means: do not use the file. In the run of
2026-12-19 the command printed **nothing** when its output was captured (not a terminal) and
exited with 0; `gh` was not run in a terminal, so its text for a person is not recorded here.
To see what was checked, ask for JSON (`--format json`). For v0.3.1 it showed:

```
predicateType       https://slsa.dev/provenance/v1
repository          https://github.com/zystem/nim-promlite
signer workflow     https://github.com/zystem/nim-promlite/.github/workflows/release.yml@refs/heads/main
workflow commit     2a1fb59e01d6009fb17a7c5161fb2164add2b3ed
runner              github-hosted
```

To check the SBOM attestation as well:

```bash
gh attestation verify promlite-VERSION.tar.gz --repo zystem/nim-promlite \
  --predicate-type https://cyclonedx.org/bom
```

The same command with `--predicate-type https://cyclonedx.org/bom` exited with 0 and the JSON
showed `https://cyclonedx.org/bom`.

To check against the bundle file from the release (exit code 0 on 2026-12-19; `gh` may still
need the network for GitHub's trusted root):

```bash
gh attestation verify promlite-VERSION.tar.gz --repo zystem/nim-promlite \
  --bundle promlite-VERSION.tar.gz.intoto.jsonl
```

## Check that the archive is the tag

```bash
git clone --branch vVERSION https://github.com/zystem/nim-promlite
git -C nim-promlite archive --format=tar --prefix=promlite-VERSION/ vVERSION | sha256sum
gzip -dc promlite-VERSION.tar.gz | sha256sum
```

The two sums must be equal: the tar inside the release file is what `git archive` makes from the
tag. Checked on 2026-12-19 for v0.3.1 (the real release file): both printed
`005992f7b32e1a5c321259a0e45902eef19816994cac26022012e78c62c5b8b2`. The compressed
file is **not** byte-equal to the output of `gzip -9n` (the gzip headers differ), so compare the
tar, not the `.tar.gz`.

## Tags

Version tags are **not signed** yet: signing a tag needs a key of the maintainer. See the
[roadmap](ROADMAP.md).
