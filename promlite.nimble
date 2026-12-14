version       = "0.3.1"
author        = "Andrii Zahriadskyi"
description   = "Snapshot-oriented library for small long-running Prometheus exporters"
license       = "MIT"
srcDir        = "src"
skipDirs      = @["tests", "examples"]
installFiles  = @["COPYING"]

requires "nim >= 2.2.12",
         "https://github.com/zystem/nim-bearssl-tls#v0.1.3"

task test, "Run tests":
  exec "nim c -r --threads:on --path:src --nimcache:build/nimcache tests/t_basic.nim"
