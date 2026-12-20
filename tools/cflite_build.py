"""Builds the fuzz targets for ClusterFuzzLite (called by .clusterfuzzlite/build.sh).

The environment is the one of the OSS-Fuzz base-builder image: CC, CFLAGS, LIB_FUZZING_ENGINE, OUT
and SRC. Each target is one C file in tests/fuzz with a seed corpus in tests/fuzz/corpus/<dir>.
"""
import os
import pathlib
import shlex
import subprocess
import sys
import zipfile
import importlib.util


def load_targets():
    """The list of targets is in tools/fuzz.py (the one entry point), and only there."""
    path = pathlib.Path(__file__).resolve().parent / "fuzz.py"
    spec = importlib.util.spec_from_file_location("promlite_fuzz", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.TARGETS  # target name -> corpus directory


TARGETS = load_targets()


def need(name):
    value = os.environ.get(name, "")
    if not value:
        sys.exit(f"cflite_build: {name} is not set")
    return value


def main():
    root = pathlib.Path(__file__).resolve().parent.parent
    out = pathlib.Path(need("OUT"))
    cc = need("CC")
    cflags = shlex.split(os.environ.get("CFLAGS", ""))
    engine = shlex.split(need("LIB_FUZZING_ENGINE"))
    for name, corpus in TARGETS.items():
        source = root / "tests" / "fuzz" / (name + ".c")
        subprocess.run([cc, *cflags, str(source), "-o", str(out / name), *engine], check=True)
        seeds = sorted((root / "tests" / "fuzz" / "corpus" / corpus).iterdir())
        with zipfile.ZipFile(out / (name + "_seed_corpus.zip"), "w") as z:
            for seed in seeds:
                z.write(seed, seed.name)
        print(f"cflite_build: {name}: built, {len(seeds)} seeds")


if __name__ == "__main__":
    main()
