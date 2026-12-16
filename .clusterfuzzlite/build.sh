#!/bin/sh
# ClusterFuzzLite demands a build.sh; all the logic is in the Python script.
set -eu
exec python3 -I "${SRC:?SRC is not set}/nim-promlite/tools/cflite_build.py"
