"""Installs Nim for a CI runner from zystem/nim-pkg: the only source of Nim of this project.

Where the files come from: the release of https://github.com/zystem/nim-pkg named in
tools/nim_packages.json (tag, file name, SHA-256 for each version and CPU). This script
  1. downloads the .deb of the version for this CPU (amd64 or arm64) over https,
  2. checks its SHA-256 against the one pinned in tools/nim_packages.json, before anything is read,
  3. runs `gh attestation verify FILE --repo zystem/nim-pkg` (a signed SLSA build provenance; needs
     `gh` and GH_TOKEN) and stops when it fails,
  4. unpacks the deb with the standard library into $RUNNER_TEMP (no root, no dpkg) and puts its
     /opt/nim/bin on the PATH of the later steps of the job ($GITHUB_PATH),
  5. runs `nim --version` and stops when it is not the version asked for.
Nothing comes from nim-lang.org, choosenim or the distribution. No shell: the only program it
starts is `gh`, and `nim` to read its version, each with an argument list.

Usage (in CI, after actions/checkout; the step needs `env: GH_TOKEN: ${{ github.token }}`):
    python3 -I tools/install_nim.py [VERSION]        # VERSION defaults to "default" of the JSON file
To change the version of the project, change "default" in tools/nim_packages.json; to add one, add
its tag, file names and SHA-256 (from the SHA256SUMS of the nim-pkg release), with the same check by
hand. The versions of the test matrix in .github/workflows/ci.yml are the library's supported list.
"""
import hashlib
import io
import json
import os
import platform
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCH = {"x86_64": "amd64", "aarch64": "arm64", "arm64": "arm64"}


def fail(message: str) -> int:
    print(f"install_nim: {message}", file=sys.stderr)
    return 1


def deb_data(deb: bytes) -> bytes:
    """The bytes of data.tar.* inside a .deb (an `ar` archive)."""
    if deb[:8] != b"!<arch>\n":
        raise ValueError("not an ar archive")
    pos = 8
    while pos + 60 <= len(deb):
        header = deb[pos:pos + 60]
        name = header[:16].decode("ascii").strip().rstrip("/")
        size = int(header[48:58])
        pos += 60
        if name.startswith("data.tar"):
            return deb[pos:pos + size]
        pos += size + size % 2
    raise ValueError("no data.tar member")


def main() -> int:
    temp, github_path = os.environ.get("RUNNER_TEMP"), os.environ.get("GITHUB_PATH")
    if not temp or not github_path:
        return fail("RUNNER_TEMP and GITHUB_PATH must be set (this runs in CI)")
    table = json.loads((HERE / "nim_packages.json").read_text(encoding="utf-8"))
    version = sys.argv[1] if len(sys.argv) > 1 else table["default"]
    arch = ARCH.get(platform.machine())
    if arch is None:
        return fail(f"no package for the CPU {platform.machine()!r}")
    entry = table["packages"].get(version)
    if entry is None:
        return fail(f"Nim {version} is not in tools/nim_packages.json "
                    f"(have: {', '.join(table['packages'])}); it must be published by zystem/nim-pkg")
    file = entry[arch]["file"]
    url = f"https://github.com/{table['repository']}/releases/download/{entry['tag']}/{file}"
    with urllib.request.urlopen(url, timeout=300) as r:
        data = r.read()
    got = hashlib.sha256(data).hexdigest()
    if got != entry[arch]["sha256"]:
        return fail(f"SHA-256 of {file} is {got}, expected {entry[arch]['sha256']}")
    work = Path(temp) / f"nim-{version}-{arch}"
    work.mkdir(parents=True, exist_ok=True)
    deb = work / file
    deb.write_bytes(data)
    verify = subprocess.run(["gh", "attestation", "verify", str(deb), "--repo", table["repository"]],
                            capture_output=True, text=True, timeout=300)
    if verify.returncode != 0:
        return fail(f"gh attestation verify failed:\n{(verify.stdout + verify.stderr)[-2000:]}")
    root = work / "root"
    with tarfile.open(fileobj=io.BytesIO(deb_data(data)), mode="r:*") as t:
        t.extractall(root, filter="tar")              # the links in usr/bin point to /opt/nim: unused
    bindir = root / "opt" / "nim" / "bin"
    for tool in ("nim", "nimble"):
        if not (bindir / tool).is_file():
            return fail(f"{bindir / tool} is missing")
    shown = subprocess.run([str(bindir / "nim"), "--version"], capture_output=True, text=True,
                           timeout=60)
    first = shown.stdout.splitlines()[0] if shown.stdout else ""
    if shown.returncode != 0 or f"Version {version} " not in first + " ":
        return fail(f"`nim --version` says {first!r}, not {version}")
    with open(github_path, "a", encoding="utf-8") as f:
        f.write(f"{bindir}\n")
    print(f"install_nim: Nim {version} ({arch}) from {table['repository']} {entry['tag']}, "
          f"SHA-256 {got}, attestation verified, in {bindir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
