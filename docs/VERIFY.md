# Verify a release

How to check that a release file of `promlite` is the one the project built, and from which
commit. A how-to page. Written 2026-12-17.

**Status: not run.** The release workflow (`.github/workflows/release.yml`) is new and has not
made a release yet. The commands below are the ones the workflow itself runs at its end
(`tools/release.py verify`); the output shown after each is what the tools print in general, and
is replaced by a real transcript when the first release has been verified.

## What a release holds

Each release on <https://github.com/zystem/nim-promlite/releases> has these files (from the first
release made by the workflow):

| File | What it is |
|---|---|
| `promlite-VERSION.tar.gz` | The source of the tag (`git archive`), gzip with a fixed time stamp: the same commit gives the same bytes |
| `promlite-VERSION.sbom.cdx.json` | Software bill of materials (CycloneDX 1.5): nim, nim-bearssl-tls (pinned tag) and the vendored darkhttpd |
| `SHA256SUMS` | SHA-256 of the three files above |
| `promlite-VERSION.tar.gz.intoto.jsonl` | Signed build provenance (GitHub artifact attestation, in-toto) |
| `promlite-VERSION.tar.gz.sbom.intoto.jsonl` | Signed attestation of the SBOM |

The provenance is **SLSA Build L2**: GitHub signs it with its own key (Sigstore), and says which
workflow, which commit and which runner made the file. It is not L3: the build steps and the
signing steps are in one workflow file that the maintainer can change.

## Check the integrity (the file is not damaged)

```bash
sha256sum --check --ignore-missing SHA256SUMS
```

Prints `promlite-VERSION.tar.gz: OK` for each file you downloaded.

## Check who made it (the file is the one the project built)

You need the [GitHub CLI](https://cli.github.com/) (`gh`), version 2.49 or later.

```bash
gh attestation verify promlite-VERSION.tar.gz --repo zystem/nim-promlite
```

On success `gh` prints `✓ Verification succeeded!` and the workflow, the repository and the
commit that built the file. Any other result means: do not use the file.

To check the SBOM attestation as well:

```bash
gh attestation verify promlite-VERSION.tar.gz --repo zystem/nim-promlite \
  --predicate-type https://cyclonedx.org/bom
```

To check without network access to GitHub's API, use the bundle file:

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
tag. Checked on 2026-12-17 for the commit of this page's change (a local copy, not a release):
both printed `f0162f7c447254e67a1a8af12bf80082ba806d76a3e60135171c35bfa09f4a9c`. The compressed
file is **not** byte-equal to the output of `gzip -9n` (the gzip headers differ), so compare the
tar, not the `.tar.gz`.

## Tags

Version tags are **not signed** yet: signing a tag needs a key of the maintainer. See the
[roadmap](ROADMAP.md).
