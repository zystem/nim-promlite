"""Measures the line coverage of the tests with gcov and writes the result as JUnit XML.

Both test programs (tests/t_basic.nim, tests/t_tlsglue.nim) are built with `--coverage`, run, and
the .gcda files they leave are read with `gcov --json-format`. The Nim compiler writes `#line`
directives, so gcov reports lines of the .nim files themselves. A line counts as covered when any
run executed it (the test programs start child processes, and each leaves its own .gcda data).

Two groups are reported, because they are different code:
  * `nim`: src/promlite.nim and src/promlite/tlsglue.nim, the code this project writes. It must
    reach --min percent (80 by default); below that the run fails.
  * `vendored C`: src/promlite/vendor/*.c, darkhttpd 1.17 changed to call the TLS hooks. Most of
    its lines are features this exporter does not use (directory listing, keep-alive, logging,
    daemonizing). It is reported, with its number, and is not part of the threshold.

Standard library only; no shell. Needs `nim`, a C compiler and `gcov` (GCC). Usage:
    python3 -I tools/coverage.py [--min 80] [--junit build/junit-coverage/coverage.xml]
"""
import argparse
import gzip
import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROGRAMS = ("t_basic", "t_tlsglue")
NIM_SOURCES = ("src/promlite.nim", "src/promlite/tlsglue.nim")
VENDORED_DIR = "src/promlite/vendor/"


def run(args: list[str], env: dict[str, str] | None = None) -> None:
    subprocess.run(args, cwd=ROOT, env=env, check=True)


def build_and_run(name: str, cache: Path, junit_dir: Path) -> None:
    exe = cache.parent / f"{name}_cov"
    run(["nim", "c", "--hints:off", "--threads:on", "--lineDir:on",
         "--passC:--coverage", "--passL:--coverage", "--path:src",
         f"--nimcache:{cache}", f"-o:{exe}", f"tests/{name}.nim"])
    env = dict(os.environ, PROMLITE_JUNIT_DIR=str(junit_dir))
    run([str(exe)], env=env)


def read_gcov(cache: Path, work: Path) -> dict[str, dict[int, int]]:
    """Line counts by source path (relative to the repository), merged over every .gcda."""
    counts: dict[str, dict[int, int]] = {}
    for gcda in sorted(cache.glob("*.gcda")):
        if "promlite" not in gcda.name and "darkhttpd" not in gcda.name:
            continue
        subprocess.run(["gcov", "--json-format", "-o", str(cache), str(gcda)], cwd=work,
                       capture_output=True, check=True)
    for path in sorted(work.glob("*.gcov.json.gz")):
        with gzip.open(path, "rt") as f:
            data = json.load(f)
        for entry in data["files"]:
            file = Path(entry["file"])
            file = file if file.is_absolute() else Path(data.get("current_working_directory", "."))/file
            try:
                rel = file.resolve().relative_to(ROOT).as_posix()
            except ValueError:
                continue
            lines = counts.setdefault(rel, {})
            for line in entry["lines"]:
                lines[line["line_number"]] = max(lines.get(line["line_number"], 0), line["count"])
    return counts


def percent(files: list[str], counts: dict[str, dict[int, int]]) -> tuple[int, int]:
    covered = total = 0
    for f in files:
        for n in counts.get(f, {}).values():
            total += 1
            covered += 1 if n > 0 else 0
    return covered, total


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--min", type=float, default=80.0, help="least percent of covered Nim lines")
    ap.add_argument("--junit", default="build/junit-coverage/coverage.xml")
    ap.add_argument("--dir", default="build/coverage", help="where the builds and reports go")
    args = ap.parse_args()
    base = (ROOT / args.dir).resolve()
    junit_path = (ROOT / args.junit).resolve()
    junit_path.parent.mkdir(parents=True, exist_ok=True)

    test_junit = base / "junit-tests"
    for name in PROGRAMS:
        cache = base / f"nimcache-{name}"
        build_and_run(name, cache, test_junit)
    counts: dict[str, dict[int, int]] = {}
    for name in PROGRAMS:
        with tempfile.TemporaryDirectory(prefix="promlite-gcov-") as work:
            for rel, lines in read_gcov(base / f"nimcache-{name}", Path(work)).items():
                merged = counts.setdefault(rel, {})
                for n, c in lines.items():
                    merged[n] = max(merged.get(n, 0), c)

    vendored = sorted(f for f in counts if f.startswith(VENDORED_DIR))
    groups = {"nim": list(NIM_SOURCES), "vendored C": vendored}
    suite = ET.Element("testsuite", name="coverage")
    report = []
    failed = False
    for group, files in groups.items():
        covered, total = percent(files, counts)
        pct = 100.0 * covered / total if total else 0.0
        report.append(f"{group}: {covered}/{total} lines, {pct:.1f}%")
        for f in files:
            c, t = percent([f], counts)
            report.append(f"  {f}: {c}/{t} lines, {100.0 * c / t if t else 0.0:.1f}%")
        case = ET.SubElement(suite, "testcase", name=f"{group} lines")
        props = ET.SubElement(case, "properties")
        for k, v in (("lines_covered", covered), ("lines_total", total), ("percent", f"{pct:.2f}")):
            ET.SubElement(props, "property", name=k, value=str(v))
        if group == "nim":
            ok = total > 0 and pct >= args.min
            ET.SubElement(props, "property", name="minimum_percent", value=str(args.min))
            if not ok:
                failed = True
                ET.SubElement(case, "failure", message=f"{pct:.1f}% < {args.min}% of the Nim lines")
        if group == "vendored C" and not files:
            failed = True
            ET.SubElement(case, "error", message="no coverage data for the vendored C code")
    suite.set("tests", str(len(suite)))
    suite.set("failures", str(sum(1 for c in suite if c.find("failure") is not None)))
    suite.set("errors", str(sum(1 for c in suite if c.find("error") is not None)))
    root = ET.Element("testsuites")
    root.append(suite)
    ET.ElementTree(root).write(junit_path, encoding="utf-8", xml_declaration=True)
    text = "\n".join(report) + "\n"
    (base / "summary.txt").write_text(text)
    print(text, end="")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
