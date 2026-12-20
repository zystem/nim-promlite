"""Installs Nim 2.4.0 for linux arm64 on a CI runner: nim-lang.org has no binary for it.

The archive is the one built from the Nim 2.4.0 source by https://github.com/zystem/Nim (release
arm64-nim-2.4.0). It is checked against the SHA-256 below before anything is unpacked, and the
unpacked bin/ directory is put on the PATH of the later steps of the job (GITHUB_PATH).

Everything is done with the standard library: urllib, hashlib, tarfile, no shell.
"""
import hashlib
import os
import sys
import tarfile
import urllib.request
from pathlib import Path

VERSION = "2.4.0"
URL = ("https://github.com/zystem/Nim/releases/download/arm64-nim-2.4.0/"
       "nim-2.4.0-linux_arm64.tar.xz")
SHA256 = "1524ab802ab20ff5abd812af3e7aa2d0541426c3c1b0e91001ee37125308082f"


def main() -> int:
    temp = os.environ.get("RUNNER_TEMP")
    github_path = os.environ.get("GITHUB_PATH")
    if not temp or not github_path:
        print("install_nim_arm64: RUNNER_TEMP and GITHUB_PATH must be set (this runs in CI)",
              file=sys.stderr)
        return 2
    work = Path(temp)
    archive = work / f"nim-{VERSION}-linux_arm64.tar.xz"
    with urllib.request.urlopen(URL, timeout=120) as r:       # https only
        data = r.read()
    got = hashlib.sha256(data).hexdigest()
    if got != SHA256:
        print(f"install_nim_arm64: SHA-256 is {got}, expected {SHA256}", file=sys.stderr)
        return 1
    archive.write_bytes(data)
    with tarfile.open(archive, "r:xz") as t:
        t.extractall(work, filter="data")                     # refuses paths outside work
    bindir = work / f"nim-{VERSION}" / "bin"
    for tool in ("nim", "nimble"):
        if not (bindir / tool).is_file():
            print(f"install_nim_arm64: {bindir / tool} is missing", file=sys.stderr)
            return 1
    with open(github_path, "a", encoding="utf-8") as f:
        f.write(f"{bindir}\n")
    print(f"install_nim_arm64: Nim {VERSION} in {bindir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
