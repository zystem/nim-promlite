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
  # Each test program writes JUnit XML to build/junit; the checker reads it afterwards. A report
  # that is missing or not closed fails the run, even when the test program exited with 0.
  rmDir "build/junit"
  exec "nim c -r --threads:on --path:src --nimcache:build/nimcache tests/t_check_junit.nim"
  exec "nim c -r --threads:on --path:src --nimcache:build/nimcache tests/t_basic.nim"
  exec "nim c -r --path:src --nimcache:build/nimcache-tools -o:build/check_junit tools/check_junit.nim build/junit/t_check_junit.xml build/junit/t_basic.xml"
