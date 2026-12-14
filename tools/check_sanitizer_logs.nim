## Fails when a sanitizer wrote a report. The test programs start child processes (test
## servers) whose exit code and stderr the tests do not read, so the sanitizers are told to write
## their reports to files (`log_path=DIR/asan`, `log_path=DIR/ubsan`), and this program looks there.
## Usage: check_sanitizer_logs DIR   (exit 0 only when DIR has no report file)

import std/[algorithm, os, strutils]

proc reportFiles*(dir: string): seq[string] =
  ## Paths of the report files in `dir` (the sanitizers add `.PID` to the log_path).
  if dirExists(dir):
    for kind, path in walkDir(dir):
      if kind == pcFile and extractFilename(path).split('.')[0] in ["asan", "ubsan"]:
        result.add(path)
  result.sort()

when isMainModule:
  if paramCount() != 1:
    stderr.writeLine "usage: check_sanitizer_logs DIR"
    quit(2)
  let found = reportFiles(paramStr(1))
  if found.len == 0:
    echo paramStr(1), ": no sanitizer report"
  else:
    for path in found:
      echo "==== ", path
      echo readFile(path)
    echo found.len, " sanitizer report(s) in ", paramStr(1)
    quit(1)
