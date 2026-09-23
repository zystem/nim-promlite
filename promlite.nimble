version       = "0.2.0"
author        = "Andrii Zahriadskyi"
description   = "Snapshot-oriented library for small long-running Prometheus exporters"
license       = "MIT"
srcDir        = "src"
skipDirs      = @["tests", "examples"]
installFiles  = @["COPYING"]

requires "nim >= 2.0.0"

task test, "Run tests":
  exec "nim c -r --threads:on --path:src --nimcache:build/nimcache tests/t_basic.nim"
