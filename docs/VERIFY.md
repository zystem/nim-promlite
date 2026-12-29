# Verify a release

How to check that a version of `promlite` is the one the maintainer made. A how-to page.
Written 2026-12-20.

**Status: run on 2026-12-20, for `v0.3.2` and `v0.3.3`.** A release of `promlite` is a **tag signed with
the maintainer's SSH key** and nothing else: no archive, no SBOM, no attestation file (a library
is used from source by `nimble`, so there is no file to sign). The tags `v0.3.2` and `v0.3.3` were checked in a
fresh clone from GitHub with the commands below, and GitHub shows it as *Verified* (the API says
`verified: true`, reason `valid`). Not run: a check by someone other than the maintainer, on
another system, or with the key of a second maintainer. The tags `v0.3.1` and older are not
signed. `v0.3.1` has release files that were made once by a workflow that is removed now; they
stay as they are and are not a promise for later versions.

## The key

| | |
|---|---|
| Type | ED25519 (SSH) |
| Fingerprint | `SHA256:lW4afK66UsIcTD4xXiwz2vutEsLvEYqYk+pTx+MuPHo` |
| Public key | `ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHPp5WWSw0xFjlzPEtln90NY8dc7MUvkun/14yTINPM/` |

The same key is added to the maintainer's GitHub account as a *signing key*, so that GitHub shows
the tag as *Verified*. Check the fingerprint with a second source (this page, the profile of the
maintainer on GitHub, and `SECURITY.md`): they must agree.

## The second signer

A second maintainer can make a release when the owner cannot (see
[GOVERNANCE.md](../GOVERNANCE.md)). Her key is a second line of [allowed_signers](allowed_signers)
(added 2026-12-28; the line has `namespaces="git"`: the key is accepted for git signatures only):

| | |
|---|---|
| Fingerprint | `SHA256:CJ6sDaGpNVxXxgfEprcfe2dzmDGtEaJmmhc2vsnVSgU` |
| Public key | `ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIB7KC9/qbsWxk9Uhvxkzbp0bP8tr60UZM7a+DdjtddsN` |

Not run: no tag has been signed with this key yet, and `git tag -v` has not been run with it. The
first tag of hers is checked in a fresh clone before it is relied on, and this page then says so.

## Check a tag

```bash
git clone https://github.com/zystem/nim-promlite
cd nim-promlite
printf '%s\n' '* ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHPp5WWSw0xFjlzPEtln90NY8dc7MUvkun/14yTINPM/' > allowed_signers
git -c gpg.format=ssh -c gpg.ssh.allowedSignersFile=allowed_signers tag -v v0.3.3
```

On success `git` prints `Good "git" signature … ED25519 key SHA256:lW4afK66UsIcTD4xXiwz2vutEsLvEYqYk+pTx+MuPHo`, then the tag. Any other result
means: do not use the tag. Output of the check of `v0.3.3` on 2026-12-20 (exit code 0):

```text
Good "git" signature for * with ED25519 key SHA256:lW4afK66UsIcTD4xXiwz2vutEsLvEYqYk+pTx+MuPHo
object 305a7c495239ac0043093737105560dae24c6393
type commit
tag v0.3.3
tagger andrii.zagriadskyi <azystem@gmail.com> 1797801528 +0200

promlite 0.3.3
```

GitHub: `verified: true`, reason `valid`. The tag points to the commit `305a7c4`, the merge of
pull request 37.

`nimble` installs from the tag as `requires "https://github.com/zystem/nim-promlite#vVERSION"`;
`nimble` does not check the signature, so check the tag first, or pin the commit that the tag
points to (`git rev-parse vVERSION^{commit}`).

## Who checks the tag in CI

On a pushed tag `vX.Y.Z` the workflow `.github/workflows/release.yml` (the shared workflow
`release-library.yml` of zystem/ci) fails unless the tag is annotated, signed with a key in
[allowed_signers](allowed_signers) and on `main`. It then makes a GitHub release with the notes of
the CHANGELOG and no files. Not run: it has not seen a tag yet; the first one is the next release.

## What is not signed

- Tags before `v0.3.2`.
- Commits (only the tag is signed; the checks of `main` are in the branch protection).
