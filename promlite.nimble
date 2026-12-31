version       = "0.3.4"
author        = "Andrii Zahriadskyi"
description   = "Snapshot-oriented library for small long-running Prometheus exporters"
license       = "MIT"
srcDir        = "src"
skipDirs      = @["tests", "examples"]
# No installFiles: nimble looks for them inside srcDir (src/), they are in the repository root, and
# it then installed an EMPTY package (0.3.0 to 0.3.3). tools/install_check.py guards this.

requires "nim >= 2.2.12",
         "https://github.com/zystem/nim-bearssl-tls#v0.3.23"

task test, "Run tests":
  # Each test program writes JUnit XML to build/junit; the checker reads it afterwards. A report
  # that is missing or not closed fails the run, even when the test program exited with 0.
  # The tests run twice: with TLS, and built with -d:promliteNoTls (build/junit-notls).
  rmDir "build/junit"
  rmDir "build/junit-notls"
  exec "nim c -r --threads:on --path:src --nimcache:build/nimcache tests/t_check_junit.nim"
  exec "nim c -r --threads:on --path:src --nimcache:build/nimcache -o:build/t_basic tests/t_basic.nim"
  exec "nim c -r --threads:on --path:src --nimcache:build/nimcache-glue -o:build/t_tlsglue tests/t_tlsglue.nim"
  putEnv "PROMLITE_JUNIT_DIR", "build/junit-notls"
  exec "nim c -r --threads:on -d:promliteNoTls --path:src --nimcache:build/nimcache-notls-t -o:build/t_basic_notls tests/t_basic.nim"
  delEnv "PROMLITE_JUNIT_DIR"
  exec "nim c -r --path:src --nimcache:build/nimcache-tools -o:build/check_junit tools/check_junit.nim build/junit/t_check_junit.xml build/junit/t_basic.xml build/junit/t_tlsglue.xml build/junit-notls/t_basic.xml"

task installcheck, "nimble install into a clean NIMBLE_DIR, then import promlite from it (needs network)":
  rmDir "build/junit-install"
  exec "python3 -I tools/install_check.py build/junit-install/install.xml"
  exec "nim c -r --hints:off --path:src --nimcache:build/nimcache-tools -o:build/check_junit tools/check_junit.nim build/junit-install/install.xml"

task coverage, "Line coverage of the tests with gcov; fails below 80% of the Nim lines (needs GCC)":
  rmDir "build/junit-coverage"
  exec "python3 -I tools/coverage.py --junit build/junit-coverage/coverage.xml"
  exec "nim c -r --hints:off --path:src --nimcache:build/nimcache-tools -o:build/check_junit tools/check_junit.nim build/junit-coverage/coverage.xml"

task repeatable, "Build examples/basic.nim three times and compare the SHA-256 of the files":
  rmDir "build/junit-repeatable"
  exec "python3 -I tools/repeatable.py build/junit-repeatable/repeatable.xml"
  exec "nim c -r --hints:off --path:src --nimcache:build/nimcache-tools -o:build/check_junit tools/check_junit.nim build/junit-repeatable/repeatable.xml"

task hardening, "Check that the vendored C core is built with its own hardening flags":
  rmDir "build/junit-hardening"
  exec "python3 -I tools/hardening_check.py build/junit-hardening/hardening.xml"
  exec "nim c -r --hints:off --path:src --nimcache:build/nimcache-tools -o:build/check_junit tools/check_junit.nim build/junit-hardening/hardening.xml"

task sanitize, "Run the tests under AddressSanitizer, LeakSanitizer and UBSan":
  # Reports of the child processes (test servers) go to files in build/sanitizer-logs, because
  # the tests do not read the stderr or the exit code of every child. Every check below must pass.
  rmDir "build/junit-asan"
  rmDir "build/sanitizer-logs"
  mkDir "build/sanitizer-logs"
  putEnv "ASAN_OPTIONS", "log_path=build/sanitizer-logs/asan"
  putEnv "UBSAN_OPTIONS", "print_stacktrace=1:log_path=build/sanitizer-logs/ubsan"
  putEnv "PROMLITE_JUNIT_DIR", "build/junit-asan"
  exec "nim c -r --hints:off --threads:on -d:useMalloc --debugger:native --passC:-fsanitize=address,undefined --passL:-fsanitize=address,undefined --passC:-fno-sanitize-recover=undefined --path:src --nimcache:build/nimcache-asan -o:build/t_basic_asan tests/t_basic.nim"
  delEnv "ASAN_OPTIONS"
  delEnv "UBSAN_OPTIONS"
  delEnv "PROMLITE_JUNIT_DIR"
  exec "nim c -r --hints:off --path:src --nimcache:build/nimcache-tools -o:build/check_sanitizer_logs tools/check_sanitizer_logs.nim build/sanitizer-logs"
  exec "nim c -r --hints:off --path:src --nimcache:build/nimcache-tools -o:build/check_junit tools/check_junit.nim build/junit-asan/t_basic.xml"

task prometheus, "Scrape an HTTPS exporter with a real Prometheus (needs Docker, openssl, python3)":
  rmDir "build/junit-prometheus"
  exec "nim c --hints:off --threads:on --path:src --nimcache:build/nimcache -o:build/t_basic tests/t_basic.nim"
  exec "python3 -I tools/prometheus_check.py build/t_basic build/junit-prometheus/prometheus.xml"
  exec "nim c -r --hints:off --path:src --nimcache:build/nimcache-tools -o:build/check_junit tools/check_junit.nim build/junit-prometheus/prometheus.xml"
