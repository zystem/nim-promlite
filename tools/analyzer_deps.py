"""Puts the nimble packages of promlite into $NIM_ANALYZER_DEPS, one folder each, for nim-analyzer.

The analyser runs in a container without network and without nimble, so the packages are
fetched here: `nim-bearssl-tls` at the tag that `promlite.nimble` requires, and `nim-bearssl` at
the commit that this tag requires in its own `bearssl_tls.nimble`. Nothing is pinned twice: a new
tag in `promlite.nimble` (a Renovate pull request) is followed by this script.

Standard library only: urllib, tarfile, re, no shell. Called by the shared workflow
zystem/ci nim-analyzer.yml (`deps-script`).
"""
import os
import re
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TLS_REPO = "zystem/nim-bearssl-tls"
SSL_REPO = "zystem/nim-bearssl"
BEARSSL_REPO = "zystem/BearSSL"
SHA1 = re.compile(r"[0-9a-f]{40}")
TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")


def fetch(repo: str, ref: str, dest: Path) -> str:
    """Downloads the archive of `ref` of a public GitHub repository into dest, as nimble installs it.

    Only the folder named by `srcDir` of the package's .nimble file is kept (the whole tree when
    there is none). Returns the text of the .nimble file."""
    url = f"https://codeload.github.com/{repo}/tar.gz/{ref}"
    archive = dest.with_suffix(".tar.gz")
    with urllib.request.urlopen(url, timeout=120) as r:     # https only
        archive.write_bytes(r.read())
    work = dest.with_suffix(".work")
    work.mkdir()
    with tarfile.open(archive, "r:gz") as t:
        for m in t.getmembers():
            # the archive has one top folder `<repo>-<ref>`; it is dropped
            parts = Path(m.name).parts[1:]
            if not parts:
                continue
            m.name = str(Path(*parts))
            t.extract(m, work, filter="data")                # refuses paths outside work
    archive.unlink()
    nimble_file = next(work.glob("*.nimble"), None)
    nimble_text = nimble_file.read_text() if nimble_file else ""
    s = re.search(r'^srcDir\s*=\s*"([^"]+)"', nimble_text, re.M)
    src = work / s.group(1) if s else work
    if not src.is_dir() or src.resolve() != work.resolve() and work.resolve() not in src.resolve().parents:
        raise SystemExit(f"analyzer_deps: bad srcDir in {repo}")
    src.rename(dest)
    if src != work:
        shutil.rmtree(work)
    return nimble_text


def main() -> int:
    out = os.environ.get("NIM_ANALYZER_DEPS")
    if not out:
        print("analyzer_deps: NIM_ANALYZER_DEPS must be set (nim_analyzer.py deps does it)",
              file=sys.stderr)
        return 2
    base = Path(out)
    nimble = (ROOT / "promlite.nimble").read_text()
    m = re.search(rf"github\.com/{TLS_REPO}#({TAG.pattern})", nimble)
    if not m:
        print("analyzer_deps: no nim-bearssl-tls tag in promlite.nimble", file=sys.stderr)
        return 1
    tls_nimble = fetch(TLS_REPO, f"refs/tags/{m.group(1)}", base / "bearssl_tls")
    c = re.search(rf"github\.com/{SSL_REPO}#({SHA1.pattern})", tls_nimble)
    if not c:
        print("analyzer_deps: bearssl_tls.nimble has no nim-bearssl commit", file=sys.stderr)
        return 1
    ssl_nimble = fetch(SSL_REPO, c.group(1), base / "bearssl")
    # The C sources of BearSSL are a submodule, which an archive does not hold. nimble installs
    # them from the commit that the last line of csources.versions names (the same line as the
    # `version` of bearssl.nimble: the fork's own test checks that).
    versions = base / "bearssl" / "bearssl" / "csources.versions"
    last = [ln.split() for ln in versions.read_text().splitlines()
            if ln.strip() and not ln.startswith("#")][-1]
    if f'version       = "{last[0]}"' not in ssl_nimble or not SHA1.fullmatch(last[1]):
        print("analyzer_deps: csources.versions does not match bearssl.nimble", file=sys.stderr)
        return 1
    csources = base / "bearssl" / "bearssl" / "csources"
    shutil.rmtree(csources, ignore_errors=True)
    fetch(BEARSSL_REPO, last[1], csources)
    print(f"analyzer_deps: bearssl_tls {m.group(1)}, bearssl {c.group(1)} in {base}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
