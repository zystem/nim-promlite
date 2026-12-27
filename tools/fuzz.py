"""The one entry point for fuzzing promlite.

    python3 -I tools/fuzz.py --seconds N --corpus DIR --crashes DIR [--cache DIR] --junit FILE

It builds every target in tests/fuzz with clang and libFuzzer (AddressSanitizer and UBSan), runs
them for N seconds together, and writes one JUnit test case for each target. Every runner calls
this script: the pull request job on GitHub (a few minutes) and the long run on CiNim (it was Buildbot until 2026-12-27).

Folders (they outlive the run, the script keeps nothing anywhere else except a temporary build
folder that it removes):
  --corpus DIR   DIR/<target>/ holds the corpus. An empty folder is seeded from the repository
                 (tests/fuzz/corpus/<dir>/). At the end the corpus is merged (libFuzzer -merge=1)
                 so that it does not grow without end.
  --crashes DIR  DIR/<target>/ holds each failing input (crash-*, oom-*, timeout-*, leak-*). The
                 inputs saved there, and the files in tests/fuzz/regression/<dir>/ of the
                 repository, are replayed first.

  --cache DIR    optional. A folder that outlives the run but may be wiped at any time. The built
                 targets are kept there (named by a hash of the sources, the flags and the clang
                 version), so that the next run does not build them again. The corpus is never
                 kept there. A wiped cache only makes the next run slower. There are no other
                 dependencies to fetch: the targets are C and need clang only.

Exit code 0 only when no target failed and each target measured at least 90 % of its seconds.
There is no network, no secret and no token in it.
"""
import argparse
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

# target name (tests/fuzz/<name>.c) -> directory of its seed corpus (tests/fuzz/corpus/<dir>)
TARGETS = {"http_request_fuzz": "http"}

MIN_SHARE = 0.9  # each target must measure at least this part of its seconds
SANITIZERS = ("address", "undefined")
CRASH_PREFIXES = ("crash-", "oom-", "timeout-", "leak-", "slow-unit-")
ROOT = pathlib.Path(__file__).resolve().parent.parent


def fail(message):
    sys.exit(f"fuzz: {message}")


def check_mmap_rnd_bits():
    """An ASan binary of an old runtime crashes at start when vm.mmap_rnd_bits is above 28."""
    try:
        bits = int(pathlib.Path("/proc/sys/vm/mmap_rnd_bits").read_text().strip())
    except (OSError, ValueError):
        return "unreadable"  # a file that root only can read; the run goes on
    if bits > 28:
        fail(f"vm.mmap_rnd_bits is {bits}, above 28: AddressSanitizer binaries crash at start; "
             "the owner of the machine sets it with sysctl")
    return str(bits)


def build_key(source, flags):
    """A hash of everything the binary is made of: the sources, the flags and the compiler."""
    digest = hashlib.sha256()
    version = subprocess.run(["clang", "--version"], capture_output=True, text=True, check=True)
    digest.update(version.stdout.encode())
    digest.update("\0".join(flags).encode())
    inputs = [source, *sorted((ROOT / "src" / "promlite" / "vendor").iterdir())]
    for path in inputs:
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()[:16]


def build(name, sanitizers, workdir, cache):
    source = ROOT / "tests" / "fuzz" / (name + ".c")
    if not source.is_file():
        fail(f"no source for the target {name}: {source}")
    flags = ["-fsanitize=" + ",".join(["fuzzer", *sanitizers]), "-g", "-O1",
             "-fno-omit-frame-pointer"]
    if "undefined" in sanitizers:
        flags.append("-fno-sanitize-recover=undefined")
    if cache is None:
        binary = workdir / name
    else:
        folder = cache / "build"
        folder.mkdir(parents=True, exist_ok=True)
        binary = folder / f"{name}-{build_key(source, flags)}"
        if binary.is_file():
            print(f"fuzz: {name}: built binary taken from the cache")
            return binary
        for old in folder.glob(name + "-*"):  # a binary of other sources is of no use
            old.unlink()
    part = binary.with_name(binary.name + ".part")
    subprocess.run(["clang", *flags, "-o", str(part), "--", str(source)], check=True)
    part.replace(binary)
    return binary


def files_in(folder):
    return sorted(p for p in folder.iterdir() if p.is_file()) if folder.is_dir() else []


def libfuzzer_stats(stderr):
    """The stat::name: value lines that -print_final_stats=1 writes."""
    stats = {}
    for line in stderr.splitlines():
        if line.startswith("stat::") and ": " in line:
            key, _, value = line[6:].partition(": ")
            if value.strip().isdigit():
                stats[key] = int(value.strip())
    return stats


def run_target(name, corpus_dir_name, binary, seconds, corpus_root, crashes_root, workdir):
    """Returns (result dict). 'problem' is empty for a clean run."""
    corpus = corpus_root / name
    crashes = crashes_root / name
    corpus.mkdir(parents=True, exist_ok=True)
    crashes.mkdir(parents=True, exist_ok=True)
    result = {"name": name, "requested": seconds, "measured": 0.0, "execs": 0,
              "corpus_files": 0, "problem": "", "error": ""}
    if not files_in(corpus):
        for seed in files_in(ROOT / "tests" / "fuzz" / "corpus" / corpus_dir_name):
            shutil.copy2(seed, corpus / seed.name)
    # The saved crashes and the regression inputs are replayed first (each file once).
    replay = files_in(crashes) + files_in(ROOT / "tests" / "fuzz" / "regression" / corpus_dir_name)
    if replay:
        done = subprocess.run([str(binary), *map(str, replay)], capture_output=True, text=True)
        if done.returncode != 0:
            result["problem"] = ("a saved crash or regression input fails again (exit code "
                                 f"{done.returncode}):\n{done.stderr[-4000:]}")
            return result
    before = {p.name for p in files_in(crashes)}
    started = time.monotonic()
    done = subprocess.run(
        [str(binary), f"-max_total_time={seconds}", f"-artifact_prefix={crashes}{os.sep}",
         "-print_final_stats=1", "-timeout=25", "-rss_limit_mb=2048", str(corpus)],
        capture_output=True, text=True)
    result["measured"] = time.monotonic() - started
    result["execs"] = libfuzzer_stats(done.stderr).get("number_of_executed_units", 0)
    new = [p.name for p in files_in(crashes) if p.name not in before]
    if done.returncode != 0 or new:
        result["problem"] = (f"exit code {done.returncode}; new inputs in {crashes}: "
                             f"{', '.join(new) or 'none'}\n{done.stderr[-4000:]}")
    # Merge the corpus into a new folder and replace the old one by it.
    merged = workdir / (name + "-merged")
    merged.mkdir()
    done = subprocess.run([str(binary), "-merge=1", str(merged), str(corpus)],
                          capture_output=True, text=True)
    if done.returncode != 0:
        result["error"] = f"the merge of the corpus failed (exit code {done.returncode})"
    else:
        shutil.rmtree(corpus)
        shutil.copytree(merged, corpus)
    result["corpus_files"] = len(files_in(corpus))
    return result


def write_junit(path, results, extra):
    cases = ET.Element("testsuite", name="promlite-fuzz", tests=str(len(results)))
    failures = errors = 0
    for r in results:
        case = ET.SubElement(cases, "testcase", classname="fuzz", name=r["name"],
                             time=f"{r['measured']:.1f}")
        props = ET.SubElement(case, "properties")
        values = {"seconds_requested": r["requested"], "seconds_measured": f"{r['measured']:.1f}",
                  "execs": r["execs"], "corpus_files": r["corpus_files"], **extra}
        for key, value in values.items():
            ET.SubElement(props, "property", name=key, value=str(value))
        if r["error"]:
            errors += 1
            ET.SubElement(case, "error", message=r["error"])
        elif r["problem"]:
            failures += 1
            ET.SubElement(case, "failure", message=r["problem"].split("\n", 1)[0]).text = r["problem"]
        elif r["measured"] < MIN_SHARE * r["requested"]:
            failures += 1
            ET.SubElement(case, "failure", message=(
                f"measured {r['measured']:.1f} s of {r['requested']} s, below {MIN_SHARE:.0%}"))
    cases.set("failures", str(failures))
    cases.set("errors", str(errors))
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(cases).write(path, encoding="utf-8", xml_declaration=True)
    return failures + errors


def main():
    parser = argparse.ArgumentParser(description="Fuzz every target of promlite.")
    parser.add_argument("--seconds", type=int, required=True, help="seconds for all targets")
    parser.add_argument("--corpus", type=pathlib.Path, required=True)
    parser.add_argument("--crashes", type=pathlib.Path, required=True)
    parser.add_argument("--cache", type=pathlib.Path, default=None,
                        help="a folder for built targets; it may be wiped at any time")
    parser.add_argument("--junit", type=pathlib.Path, required=True)
    parser.add_argument("--sanitizers", default=",".join(SANITIZERS),
                        help="comma separated: address, undefined (default: both)")
    args = parser.parse_args()
    if args.seconds < 1:
        fail("--seconds must be at least 1")
    sanitizers = tuple(s for s in args.sanitizers.split(",") if s)
    if not sanitizers or any(s not in SANITIZERS for s in sanitizers):
        fail(f"--sanitizers takes {', '.join(SANITIZERS)}")
    bits = check_mmap_rnd_bits() if "address" in sanitizers else "not needed"
    each = max(1, args.seconds // len(TARGETS))
    results = []
    with tempfile.TemporaryDirectory(prefix="promlite-fuzz-") as tmp:
        workdir = pathlib.Path(tmp)
        for name, corpus_dir_name in TARGETS.items():
            binary = build(name, sanitizers, workdir, args.cache)
            results.append(run_target(name, corpus_dir_name, binary, each, args.corpus,
                                      args.crashes, workdir))
    bad = write_junit(args.junit, results,
                      {"sanitizers": ",".join(sanitizers), "mmap_rnd_bits": bits})
    for r in results:
        print(f"fuzz: {r['name']}: {r['measured']:.1f} s of {r['requested']} s, "
              f"{r['execs']} execs, {r['corpus_files']} corpus files"
              + (f", FAILED: {r['problem'] or r['error']}" if r["problem"] or r["error"] else ""))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
