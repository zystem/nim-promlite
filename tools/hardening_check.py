"""Checks that the vendored C core is built with hardening flags of its own.

Why: the OpenSSF criterion `hardening` (Silver, SHOULD). Ubuntu's gcc turns the stack protector
and fortified libc calls on by itself; other toolchains (Alpine, a plain Debian image, clang
elsewhere) do not. src/promlite.nim therefore gives darkhttpd_promlite.c its own flags
(`vendoredCFlags`), and this check shows that they work even where the toolchain's defaults are
off. It builds examples/basic.nim with `-fno-stack-protector -U_FORTIFY_SOURCE` for the whole
program (that is what a toolchain without those defaults gives), then checks, as data and not as
text of a program for a person:
  1. the compile command that Nim recorded in its cache (the JSON file) for the vendored file holds
     every flag of REQUIRED_FLAGS;
  2. the program's dynamic symbol table (.dynsym, read here from the ELF file) imports
     `__stack_chk_fail` and at least one fortified `__*_chk` function. In this build nothing else
     can bring them: the Nim and BearSSL code has no stack protector and no fortify.

Linux, 64-bit ELF (x86-64 and arm64). No shell: programs run with an argument list. Usage:
    python3 -I tools/hardening_check.py REPORT.xml
Writes a JUnit XML file (read it with tools/check_junit.nim). Exit code 0 only when all checks passed.
"""
import json
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_FLAGS = ["-D_FORTIFY_SOURCE=2", "-fstack-protector-strong", "-fstack-clash-protection",
                  "-Wformat", "-Wformat-security"]
TOOLCHAIN_WITHOUT_DEFAULTS = ["--passC:-fno-stack-protector", "--passC:-U_FORTIFY_SOURCE"]
SHT_DYNSYM = 11


def dynamic_symbols(path: Path) -> set[str]:
    """Names in .dynsym of a 64-bit little-endian ELF file."""
    data = path.read_bytes()
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise ValueError(f"{path.name}: not a 64-bit little-endian ELF file")
    shoff, = struct.unpack_from("<Q", data, 0x28)
    shentsize, shnum = struct.unpack_from("<HH", data, 0x3A)
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * shentsize)
                for i in range(shnum)]
    names: set[str] = set()
    for _name, kind, _flags, _addr, offset, size, link, _info, _align, entsize in sections:
        if kind != SHT_DYNSYM:
            continue
        str_off = sections[link][4]
        for pos in range(offset, offset + size, entsize):
            name_idx, = struct.unpack_from("<I", data, pos)
            end = data.index(b"\0", str_off + name_idx)
            names.add(data[str_off + name_idx:end].decode("ascii", "replace"))
    return names


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    report = Path(sys.argv[1])
    report.parent.mkdir(parents=True, exist_ok=True)
    suite = ET.Element("testsuite", name="hardening")

    def case(name: str, problem: str, detail: str = "") -> None:
        c = ET.SubElement(suite, "testcase", name=name)
        if problem:
            ET.SubElement(c, "failure", message=problem)
        if detail:
            ET.SubElement(ET.SubElement(c, "properties"), "property", name="found", value=detail)

    with tempfile.TemporaryDirectory(prefix="promlite-hardening-") as tmp:
        cache, exe = Path(tmp) / "cache", Path(tmp) / "basic"
        p = subprocess.run(["nim", "c", "-d:release", "--threads:on", "--hints:off", "--path:src",
                            *TOOLCHAIN_WITHOUT_DEFAULTS, f"--nimcache:{cache}", f"-o:{exe}",
                            "examples/basic.nim"],
                           cwd=ROOT, capture_output=True, text=True, timeout=900)
        if p.returncode != 0:
            print((p.stdout + p.stderr)[-3000:], file=sys.stderr)
            case("build", "the build failed")
        else:
            commands = [cmd for js in cache.glob("*.json")
                        for f, cmd in json.loads(js.read_text())["compile"]
                        if f.endswith("darkhttpd_promlite.c")]
            missing = [f for f in REQUIRED_FLAGS if not commands or f not in commands[0].split()]
            case("compile flags of the vendored C file",
                 f"missing from the compile command: {missing}" if missing else "")
            symbols = dynamic_symbols(exe)
            fortified = sorted(s for s in symbols if s.startswith("__") and s.endswith("_chk"))
            case("stack protector is in the program",
                 "" if "__stack_chk_fail" in symbols else "__stack_chk_fail is not imported")
            case("fortified libc calls are in the program",
                 "" if fortified else "no __*_chk function is imported", ",".join(fortified))
    suite.set("tests", str(len(suite)))
    suite.set("failures", str(sum(1 for c in suite if c.find("failure") is not None)))
    suite.set("errors", "0")
    root = ET.Element("testsuites")
    root.append(suite)
    ET.ElementTree(root).write(report, encoding="utf-8", xml_declaration=True)
    failed = [c.get("name") for c in suite if c.find("failure") is not None]
    print("hardening: " + ("FAILED: " + ", ".join(failed) if failed else "all checks passed"))
    return 1 if failed or len(suite) < 3 else 0


if __name__ == "__main__":
    sys.exit(main())
