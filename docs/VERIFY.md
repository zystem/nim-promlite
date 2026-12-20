# Verify a release

How to check that a version of `promlite` is the one the maintainer made. A how-to page.
Written 2026-12-20.

**Status: not run.** A release of `promlite` is a **tag signed with the maintainer's SSH key**
and nothing else: no archive, no SBOM, no attestation file (a library is used from source by
`nimble`, so there is no file to sign). The key is below. The first signed tag is `v0.3.2`; this
page gets its real output when that tag exists. The tags `v0.3.1` and older are not signed.
`v0.3.1` has release files that were made once by a workflow that is removed now; they stay as
they are and are not a promise for later versions.

## The key

| | |
|---|---|
| Type | ED25519 (SSH) |
| Fingerprint | `SHA256:lW4afK66UsIcTD4xXiwz2vutEsLvEYqYk+pTx+MuPHo` |
| Public key | `ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHPp5WWSw0xFjlzPEtln90NY8dc7MUvkun/14yTINPM/` |

The same key is added to the maintainer's GitHub account as a *signing key*, so that GitHub shows
the tag as *Verified*. Check the fingerprint with a second source (this page, the profile of the
maintainer on GitHub, and `SECURITY.md`): they must agree.

## Check a tag

```bash
git clone https://github.com/zystem/nim-promlite
cd nim-promlite
printf '%s\n' '* ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHPp5WWSw0xFjlzPEtln90NY8dc7MUvkun/14yTINPM/' > allowed_signers
git -c gpg.format=ssh -c gpg.ssh.allowedSignersFile=allowed_signers tag -v v0.3.2
```

On success `git` prints `Good "git" signature … ED25519 key SHA256:lW4afK66UsIcTD4xXiwz2vutEsLvEYqYk+pTx+MuPHo`, then the tag. Any other result
means: do not use the tag. (Output: not run yet.)

`nimble` installs from the tag as `requires "https://github.com/zystem/nim-promlite#vVERSION"`;
`nimble` does not check the signature, so check the tag first, or pin the commit that the tag
points to (`git rev-parse vVERSION^{commit}`).

## What is not signed

- Tags before `v0.3.2`.
- Commits (only the tag is signed; the checks of `main` are in the branch protection).
