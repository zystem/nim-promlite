"""Checks that the build is repeatable: the same source built twice gives the same file.

Why: the OpenSSF criterion `build_repeatable` (Silver) asks for it, and a build that differs from
run to run (a time stamp, a path of the build folder, an address) cannot be checked by anyone
who builds it again. This builds examples/basic.nim, the program a user of promlite writes, twice,
each time from an empty Nim cache in a folder of its own and under another output name, and
compares the SHA-256 of the two files. A third build uses another nimcache path and another
output path again, with the same flags, to show that the path of the build folder is not in the
file.

Flags are those of a release build: `-d:release --threads:on`. Needs `nim` and a C compiler.
No shell: programs run with an argument list. Usage:
    python3 -I tools/repeatable.py REPORT.xml
Writes a JUnit XML file (read it with tools/check_junit.nim). Exit code 0 only when all the
builds have one SHA-256.
"""
import hashlib
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = "examples/basic.nim"
FLAGS = ["-d:release", "--threads:on", "--hints:off", "--path:src"]


def build(work: Path, name: str) -> tuple[Path, str]:
    """Builds the example into work/name and returns the file and its SHA-256."""
    cache = work / f"cache-{name}"
    out = work / f"out-{name}" / "basic"
    out.parent.mkdir(parents=True)
    p = subprocess.run(["nim", "c", *FLAGS, f"--nimcache:{cache}", f"-o:{out}", SOURCE],
                       cwd=ROOT, capture_output=True, text=True, timeout=900)
    if p.returncode != 0:
        raise RuntimeError((p.stdout + p.stderr)[-3000:])
    return out, hashlib.sha256(out.read_bytes()).hexdigest()


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    report = Path(sys.argv[1])
    report.parent.mkdir(parents=True, exist_ok=True)
    suite = ET.Element("testsuite", name="repeatable build")
    digests: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="promlite-repeatable-") as tmp:
        for name, sub in (("first", "a"), ("second", "b"), ("other-path", "c/d/e")):
            work = Path(tmp) / sub
            work.mkdir(parents=True)
            case = ET.SubElement(suite, "testcase", name=f"build {name}")
            start = time.time()
            try:
                path, digest = build(work, name)
                digests[name] = digest
                props = ET.SubElement(case, "properties")
                ET.SubElement(props, "property", name="sha256", value=digest)
                ET.SubElement(props, "property", name="bytes", value=str(path.stat().st_size))
            except (RuntimeError, subprocess.SubprocessError, OSError) as e:
                ET.SubElement(case, "error", message=str(e)[:3000])
            case.set("time", f"{time.time() - start:.2f}")
    same = ET.SubElement(suite, "testcase", name="all builds have one SHA-256")
    if len(digests) != 3:
        ET.SubElement(same, "error", message="a build did not finish")
    elif len(set(digests.values())) != 1:
        ET.SubElement(same, "failure",
                      message="; ".join(f"{k}={v}" for k, v in digests.items()))
    suite.set("tests", str(len(suite)))
    suite.set("failures", str(sum(1 for c in suite if c.find("failure") is not None)))
    suite.set("errors", str(sum(1 for c in suite if c.find("error") is not None)))
    root = ET.Element("testsuites")
    root.append(suite)
    ET.ElementTree(root).write(report, encoding="utf-8", xml_declaration=True)
    for k, v in digests.items():
        print(f"{k}: {v}")
    ok = len(digests) == 3 and len(set(digests.values())) == 1
    print("repeatable" if ok else "NOT repeatable")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
