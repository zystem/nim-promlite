## Stops with an error when `vm.mmap_rnd_bits` is above 28: an AddressSanitizer binary built with
## an old libasan then crashes at start now and then (`AddressSanitizer:DEADLYSIGNAL`).
## The cure is `sysctl vm.mmap_rnd_bits=28`, run as root by the owner of the machine; the CI job
## does it on its own throw-away runner before this check.

import std/strutils

const path = "/proc/sys/vm/mmap_rnd_bits"

when isMainModule:
  var bits: int
  try:
    bits = parseInt(readFile(path).strip())
  except CatchableError as e:
    stderr.writeLine "cannot read " & path & ": " & e.msg
    quit(2)
  if bits > 28:
    stderr.writeLine "vm.mmap_rnd_bits is " & $bits & ", above 28: AddressSanitizer binaries crash at start"
    quit(1)
  echo "vm.mmap_rnd_bits is ", bits
