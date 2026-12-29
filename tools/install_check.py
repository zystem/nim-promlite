"""Checks that promlite installs through nimble and that a program can then import it.

Why: with `installFiles` naming files that are not in `srcDir`, nimble installed an EMPTY package
(0.3.0 to 0.3.3: only promlite.nimble and nimblemeta.json), and every test of the repository
still passed, because the tests use `--path:src`. This script does what a user of the library
does: `nimble install` of the repository into a clean NIMBLE_DIR, a look at what was installed,
and the build and run of a small program that imports promlite from there.

Usage: python3 -I tools/install_check.py REPORT.xml
Writes a JUnit XML file (one test case for each step; read it with tools/check_junit.nim). Exit
code 0 only when every step passed. Needs network (nimble fetches nim-bearssl-tls). No shell:
programs run with an argument list.
"""
import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["promlite.nim", "promlite/tlsglue.nim", "promlite/vendor/darkhttpd.c",
         "promlite/vendor/darkhttpd_promlite.c"]
CONSUMER = 'import promlite\necho "promlite imported"\n'


def run(args, cwd, env):
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=900)
    return p.returncode, (p.stdout + p.stderr)[-3000:]


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    report = Path(sys.argv[1])
    cases = []          # (name, seconds, failure message or "")

    def step(name, fn):
        t0 = time.monotonic()
        try:
            msg = fn()
        except Exception as e:                       # a failed step is a failed test case
            msg = f"{type(e).__name__}: {e}"
        cases.append((name, time.monotonic() - t0, msg or ""))
        return not msg

    with tempfile.TemporaryDirectory(prefix="promlite-install-") as tmp:
        tmp = Path(tmp)
        nimble_dir, copy = tmp / "nimble", tmp / "repo"
        nimble_dir.mkdir()
        env = dict(os.environ, NIMBLE_DIR=str(nimble_dir))   # HOME stays: choosenim reads it

        def make_copy():
            names = [n for n in subprocess.run(
                ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0") if n]
            for n in names:
                src = ROOT / n
                if src.is_file():
                    (copy / n).parent.mkdir(parents=True, exist_ok=True)
                    (copy / n).write_bytes(src.read_bytes())
            return ""

        def install():
            rc, out = run(["nimble", "install", "-y"], copy, env)
            return "" if rc == 0 else f"nimble install exit {rc}: {out}"

        def files():
            dirs = sorted((nimble_dir / "pkgs2").glob("promlite-*"))
            if len(dirs) != 1:
                return f"expected one installed promlite, found {[d.name for d in dirs]}"
            missing = [f for f in FILES if not (dirs[0] / f).is_file()]
            return f"not installed: {missing}" if missing else ""

        def consumer():
            prog = tmp / "consumer.nim"
            prog.write_text(CONSUMER)
            rc, out = run(["nim", "c", "-r", "--hints:off", "--threads:on",
                           f"--nimblePath:{nimble_dir / 'pkgs2'}",
                           f"--nimcache:{tmp / 'cache'}", f"-o:{tmp / 'consumer'}", str(prog)],
                          tmp, env)
            return "" if rc == 0 and "promlite imported" in out else f"exit {rc}: {out}"

        ok = step("copy the repository", make_copy)
        ok = ok and step("nimble install into a clean NIMBLE_DIR", install)
        ok = ok and step("the installed package has the source and the C files", files)
        ok = ok and step("a program imports promlite from the installed package", consumer)

    suite = ET.Element("testsuite", name="install_check", tests=str(len(cases)),
                       failures=str(sum(1 for c in cases if c[2])))
    for name, secs, msg in cases:
        tc = ET.SubElement(suite, "testcase", name=name, time=f"{secs:.2f}")
        if msg:
            ET.SubElement(tc, "failure", message=msg.splitlines()[0][:200]).text = msg
    root = ET.Element("testsuites")
    root.append(suite)
    report.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(report, encoding="utf-8", xml_declaration=True)
    for name, secs, msg in cases:
        print(("FAIL " if msg else "ok   ") + name + (": " + msg if msg else ""))
    return 0 if ok and len(cases) == 4 else 1


if __name__ == "__main__":
    sys.exit(main())
