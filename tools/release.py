#!/usr/bin/env python3
"""Make, check, publish and verify the files of a promlite release.

Commands (every one is run as `python3 -I tools/release.py <command> ...`):

  build   --rev REV [--tag TAG] --out DIR   make promlite-VERSION.tar.gz, its SBOM and SHA256SUMS
  check   --rev REV --junit FILE            build twice, compare, write the result as JUnit XML
  junit   FILE                              read a JUnit XML file; fail when it is missing,
                                            not closed, has no test or holds a failure
  publish --tag TAG --dir DIR --provenance FILE --sbom-bundle FILE
                                            upload the files to the GitHub release of TAG
  verify  --tag TAG --dir DIR --repo OWNER/REPO
                                            check the attestations with `gh attestation verify`
                                            and the uploaded files against the built ones

The archive is `git archive` of the commit, compressed with a fixed time stamp, so the same
commit gives the same bytes. The tree must be clean (a build from a tree with changes or
untracked files is refused), and the version in promlite.nimble must match the tag.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TAG_RE = re.compile(r"^v[0-9]+\.[0-9]+\.[0-9]+$")
REV_RE = re.compile(r"^[A-Za-z0-9._/][A-Za-z0-9._/-]*$")  # never starts with "-"
VENDORED = {"name": "darkhttpd", "version": "1.17", "license": "ISC",
            "purl": "pkg:github/emikulic/darkhttpd", "where": "src/promlite/vendor/darkhttpd.c"}


def git(*args: str) -> bytes:
    done = subprocess.run(["git", "-C", str(REPO_ROOT), *args], check=True, capture_output=True)
    return done.stdout


def require_clean_tree() -> None:
    dirty = git("status", "--porcelain", "--untracked-files=all").decode()
    if dirty.strip():
        raise SystemExit("the working tree is not clean; a release is built from a clean tree:\n"
                         + dirty)


def resolve(rev: str) -> str:
    if not REV_RE.match(rev):
        raise SystemExit(f"not a usable revision: {rev!r}")
    return git("rev-parse", "--verify", "--end-of-options", rev + "^{commit}").decode().strip()


def nimble_text(commit: str) -> str:
    return git("show", f"{commit}:promlite.nimble").decode()


def nimble_version(text: str) -> str:
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    if not m:
        raise SystemExit("promlite.nimble has no version")
    return m.group(1)


def nimble_requires(text: str) -> list[str]:
    """The quoted strings of the `requires` statement (it may span lines)."""
    m = re.search(r"^requires\b(.*?)(?:\n\s*\n|\Z)", text, re.M | re.S)
    if not m:
        return []
    return re.findall(r'"([^"]+)"', m.group(1))


def sbom(commit: str, version: str, commit_time: str, requires: list[str]) -> dict:
    components = []
    for req in requires:
        url = re.match(r"^https://github\.com/([^/#]+)/([^/#]+?)(?:\.git)?(?:#(.+))?$", req)
        if url:
            owner, name, ref = url.group(1), url.group(2), url.group(3) or ""
            components.append({
                "type": "library", "name": name, "version": ref,
                "purl": f"pkg:github/{owner}/{name}" + (f"@{ref}" if ref else ""),
                "externalReferences": [{"type": "vcs", "url": f"https://github.com/{owner}/{name}"}],
            })
        else:
            m = re.match(r"^(\S+)\s*(.*)$", req)
            components.append({"type": "application", "name": m.group(1),
                               "version": m.group(2) or "any",
                               "description": "the Nim compiler; the version is the range the "
                                              "package accepts"})
    components.append({
        "type": "library", "name": VENDORED["name"], "version": VENDORED["version"],
        "purl": VENDORED["purl"], "licenses": [{"license": {"id": VENDORED["license"]}}],
        "properties": [{"name": "promlite:vendored-in", "value": VENDORED["where"]}],
    })
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
        "serialNumber": "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, commit)),
        "metadata": {
            "timestamp": commit_time,  # the commit's time, never the time of the build
            "component": {
                "type": "library", "name": "promlite", "version": version,
                "purl": f"pkg:github/zystem/nim-promlite@v{version}",
                "licenses": [{"license": {"id": "MIT"}}],
            },
        },
        "components": components,
    }


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build(rev: str, tag: str | None, out: Path) -> dict[str, Path]:
    """Make the files in `out`; return name -> path."""
    if tag is not None and not TAG_RE.match(tag):
        raise SystemExit(f"not a release tag: {tag!r}")
    require_clean_tree()
    commit = resolve(rev)
    text = nimble_text(commit)
    version = nimble_version(text)
    if tag is not None and tag != f"v{version}":
        raise SystemExit(f"tag {tag} does not match the version {version} in promlite.nimble")
    commit_time = git("log", "-1", "--format=%cI", commit).decode().strip()

    prefix = f"promlite-{version}"
    tar = git("archive", "--format=tar", f"--prefix={prefix}/", commit)
    raw = io.BytesIO()
    # filename="" and mtime=0: no name and no time in the gzip header, so the bytes are repeatable
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0) as gz:
        gz.write(tar)
    archive = raw.getvalue()

    out.mkdir(parents=True, exist_ok=True)
    files = {
        f"{prefix}.tar.gz": archive,
        f"{prefix}.sbom.cdx.json": (json.dumps(sbom(commit, version, commit_time,
                                                    nimble_requires(text)),
                                               indent=2, sort_keys=True) + "\n").encode(),
    }
    sums = "".join(f"{sha256(data)}  {name}\n" for name, data in sorted(files.items()))
    files["SHA256SUMS"] = sums.encode()
    paths = {}
    for name, data in files.items():
        paths[name] = out / name
        paths[name].write_bytes(data)
    return paths


def cmd_build(a: argparse.Namespace) -> int:
    paths = build(a.rev, a.tag, Path(a.out))
    for name, path in paths.items():
        print(f"{sha256(path.read_bytes())}  {name}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:  # a GitHub Actions step: tell the next steps the name of the files
        archive = next(n for n in paths if n.endswith(".tar.gz"))
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"sbom={archive[:-len('.tar.gz')]}.sbom.cdx.json\n")
    return 0


def cmd_check(a: argparse.Namespace) -> int:
    import tempfile
    cases: list[tuple[str, str | None]] = []  # (name, failure message or None)

    def case(name: str, ok: bool, why: str = "") -> None:
        cases.append((name, None if ok else why))

    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
        one = build(a.rev, None, Path(t1))
        two = build(a.rev, None, Path(t2))
        for name in one:
            case(f"same bytes twice: {name}",
                 one[name].read_bytes() == two[name].read_bytes(), "the two builds differ")
        archive = next(p for n, p in one.items() if n.endswith(".tar.gz"))
        import tarfile
        with tarfile.open(archive) as tf:
            names = tf.getnames()
        top = names[0].split("/")[0]
        for needed in ("LICENSE", "THIRD_PARTY_LICENSES", "promlite.nimble", "src/promlite.nim"):
            case(f"archive holds {needed}", f"{top}/{needed}" in names, "missing")
        case("archive holds no .git folder", not any(".git" in n.split("/") for n in names),
             "the .git folder is in it")
        bom = json.loads(next(p for n, p in one.items() if n.endswith(".cdx.json")).read_text())
        comps = {c["name"] for c in bom["components"]}
        case("SBOM names nim-bearssl-tls", "nim-bearssl-tls" in comps, f"components: {comps}")
        case("SBOM names the vendored darkhttpd", "darkhttpd" in comps, f"components: {comps}")
        case("SBOM is CycloneDX 1.5", bom["bomFormat"] == "CycloneDX"
             and bom["specVersion"] == "1.5", "wrong format")
        try:
            build(a.rev, "v0.0.0", Path(t1) / "x")
            case("a tag that does not match the version is refused", False, "it was accepted")
        except SystemExit:
            case("a tag that does not match the version is refused", True)
        try:
            build("--upload-pack=x", None, Path(t1) / "y")
            case("a revision that starts with - is refused", False, "it was accepted")
        except SystemExit:
            case("a revision that starts with - is refused", True)

    suite = ET.Element("testsuite", name="release", tests=str(len(cases)),
                       failures=str(sum(1 for _, f in cases if f)))
    for name, failure in cases:
        tc = ET.SubElement(suite, "testcase", classname="release", name=name)
        if failure:
            ET.SubElement(tc, "failure", message=failure)
    path = Path(a.junit)
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(suite).write(path, encoding="utf-8", xml_declaration=True)
    return cmd_junit(argparse.Namespace(file=str(path)))


def cmd_junit(a: argparse.Namespace) -> int:
    try:
        root = ET.parse(a.file).getroot()
    except (OSError, ET.ParseError) as e:
        print(f"{a.file}: cannot read the result: {e}", file=sys.stderr)
        return 1
    cases = list(root.iter("testcase"))
    bad = [c for c in cases if c.find("failure") is not None or c.find("error") is not None
           or c.find("skipped") is not None]
    if not cases:
        print(f"{a.file}: no test", file=sys.stderr)
        return 1
    for c in bad:
        print(f"{a.file}: FAILED {c.get('name')}", file=sys.stderr)
    print(f"{a.file}: {len(cases)} tests, {len(bad)} not passed")
    return 1 if bad else 0


def gh(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *args], check=False, capture_output=True, text=True)


def cmd_publish(a: argparse.Namespace) -> int:
    if not TAG_RE.match(a.tag):
        raise SystemExit(f"not a release tag: {a.tag!r}")
    d = Path(a.dir)
    archive = next(d.glob("promlite-*.tar.gz"))
    uploads = [archive, next(d.glob("promlite-*.sbom.cdx.json")), d / "SHA256SUMS"]
    # the attestation bundles are release assets too (the name `.intoto.jsonl` is the one that
    # OpenSSF Scorecard looks for)
    prov = d / f"{archive.name}.intoto.jsonl"
    prov.write_bytes(Path(a.provenance).read_bytes())
    sbomb = d / f"{archive.name}.sbom.intoto.jsonl"
    sbomb.write_bytes(Path(a.sbom_bundle).read_bytes())
    uploads += [prov, sbomb]
    if gh("release", "view", a.tag).returncode != 0:
        made = gh("release", "create", a.tag, "--verify-tag", "--generate-notes",
                  "--title", a.tag)
        if made.returncode != 0:
            print(made.stderr, file=sys.stderr)
            return 1
    up = gh("release", "upload", a.tag, "--clobber", *map(str, uploads))
    if up.returncode != 0:
        print(up.stderr, file=sys.stderr)
        return 1
    print("uploaded: " + ", ".join(p.name for p in uploads))
    return 0


def cmd_verify(a: argparse.Namespace) -> int:
    d = Path(a.dir)
    archive = next(d.glob("promlite-*.tar.gz"))
    failed = False
    for extra, what in (([], "provenance"),
                        (["--predicate-type", "https://cyclonedx.org/bom"], "SBOM")):
        r = gh("attestation", "verify", str(archive), "--repo", a.repo, *extra)
        print(f"{what}: {'ok' if r.returncode == 0 else 'FAILED'}")
        if r.returncode != 0:
            print(r.stderr, file=sys.stderr)
            failed = True
    # the file on the release is the file that was attested
    url = f"https://github.com/{a.repo}/releases/download/{a.tag}/{archive.name}"
    with urllib.request.urlopen(url) as resp:  # noqa: S310 (a fixed https URL)
        same = sha256(resp.read()) == sha256(archive.read_bytes())
    print(f"release asset equals the built file: {'ok' if same else 'FAILED'}")
    return 1 if failed or not same else 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("--rev", required=True)
    b.add_argument("--tag"); b.add_argument("--out", required=True); b.set_defaults(f=cmd_build)
    c = sub.add_parser("check"); c.add_argument("--rev", required=True)
    c.add_argument("--junit", required=True); c.set_defaults(f=cmd_check)
    j = sub.add_parser("junit"); j.add_argument("file"); j.set_defaults(f=cmd_junit)
    u = sub.add_parser("publish"); u.add_argument("--tag", required=True)
    u.add_argument("--dir", required=True); u.add_argument("--provenance", required=True)
    u.add_argument("--sbom-bundle", required=True); u.set_defaults(f=cmd_publish)
    v = sub.add_parser("verify"); v.add_argument("--tag", required=True)
    v.add_argument("--dir", required=True); v.add_argument("--repo", required=True)
    v.set_defaults(f=cmd_verify)
    a = p.parse_args()
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
