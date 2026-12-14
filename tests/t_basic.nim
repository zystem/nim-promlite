import std/[math, net, os, osproc, strutils, unittest]

import promlite
when not defined(promliteNoTls):
  import bearssl_tls
import junit_out

proc checkWithPromtool(metrics: string): bool =
  if findExe("promtool").len == 0:
    return true
  let path = getTempDir() / "promlite_metrics.prom"
  writeFile(path, metrics)
  let (output, exitCode) = execCmdEx("promtool check metrics < " & path)
  removeFile(path)
  if exitCode != 0:
    echo output
  exitCode == 0

proc responseBody(response: string): string =
  let headerEnd = response.find("\r\n\r\n")
  doAssert headerEnd >= 0
  response[headerEnd + 4 .. ^1]

proc rawHttpRequest(port: Port; request: string): string =
  var client = newSocket()
  defer: client.close()
  client.connect("127.0.0.1", port)
  client.send(request)
  while true:
    let chunk = client.recv(4096)
    if chunk.len == 0:
      break
    result.add(chunk)

proc httpRequest(port: Port; path: string; httpMethod = "GET"): string =
  rawHttpRequest(port, httpMethod & " " & path & " HTTP/1.1\r\n" &
    "Host: 127.0.0.1\r\n" &
    "Connection: close\r\n\r\n")

proc waitForHttp(port: Port; path: string; httpMethod = "GET"): string =
  for _ in 0 ..< 50:
    try:
      result = httpRequest(port, path, httpMethod)
      if result.len > 0:
        return
    except OSError, TimeoutError:
      sleep(50)
  raise newException(IOError, "test HTTP server did not respond")

proc freeTcpPort(): Port =
  var server = newSocket()
  defer: server.close()
  server.bindAddr(Port(0), "127.0.0.1")
  let (_, port) = server.getLocalAddr()
  port

proc collectTcpMetric(m: var MetricsBuilder) {.gcsafe.} =
  m.help("tcp_metric", "A real TCP test metric")
  m.gauge("tcp_metric", 3)

proc collectEscapedMetric(m: var MetricsBuilder) {.gcsafe.} =
  m.help("escaped_metric", "slashes \\ and newline\nok")
  m.gauge("escaped_metric", 1,
    labels = {"quote": "a\"b", "slash": "a\\b", "line": "a\nb"})

proc collectBigMetrics(m: var MetricsBuilder) {.gcsafe.} =
  m.help("big_metric", "Many samples, so the answer is many TLS records")
  for i in 0 ..< 6000:
    m.gauge("big_metric", i, labels = {"index": $i, "padding": "xxxxxxxxxxxxxxxxxxxx"})

proc collectSlowMetric(m: var MetricsBuilder) {.gcsafe.} =
  sleep(1500)
  m.help("slow_start_metric", "Metric emitted after slow initial refresh")
  m.gauge("slow_start_metric", 1)

proc collectValueMetrics(m: var MetricsBuilder) {.gcsafe.} =
  m.help("value_temperature_celsius", "Integer gauge")
  m.gauge("value_temperature_celsius", 42)
  m.help("value_ratio", "Float gauge")
  m.gauge("value_ratio", 3.5)
  m.help("value_offset", "Negative gauge")
  m.gauge("value_offset", -2)
  m.help("value_requests_total", "Integer counter")
  m.counter("value_requests_total", 7)
  m.help("value_seconds_total", "Float counter")
  m.counter("value_seconds_total", 12.25)
  m.help("value_info", "Info metric")
  m.info("value_info", labels = {"version": "1.2.3", "runtime": "nim"})
  m.help("value_cache_entries", "Labeled gauge")
  m.gauge("value_cache_entries", 9, labels = {"state": "warm", "zone": "a"})

proc checkValueMetrics(metrics: string) =
  check metrics.contains("# TYPE value_temperature_celsius gauge\n")
  check metrics.contains("value_temperature_celsius 42\n")
  check metrics.contains("# TYPE value_ratio gauge\n")
  check metrics.contains("value_ratio 3.5\n")
  check metrics.contains("# TYPE value_offset gauge\n")
  check metrics.contains("value_offset -2\n")
  check metrics.contains("# TYPE value_requests_total counter\n")
  check metrics.contains("value_requests_total 7\n")
  check metrics.contains("# TYPE value_seconds_total counter\n")
  check metrics.contains("value_seconds_total 12.25\n")
  check metrics.contains("# TYPE value_info gauge\n")
  check metrics.contains("value_info{version=\"1.2.3\",runtime=\"nim\"} 1\n")
  check metrics.contains("# TYPE value_cache_entries gauge\n")
  check metrics.contains("value_cache_entries{state=\"warm\",zone=\"a\"} 9\n")
  check checkWithPromtool(metrics)

proc runTcpTestServer(mode: string; port: Port; dataDir: string;
    tls: seq[string] = @[]) =
  let exporter = newExporter(
    tlsCertFile = (if tls.len > 0: tls[0] else: ""),
    tlsKeyFile = (if tls.len > 1: tls[1] else: ""),
    tlsClientCaFile = (if tls.len > 2: tls[2] else: ""),
    address = "127.0.0.1",
    port = int(port),
    dataDir = dataDir,
    refreshIntervalSeconds = if mode == "slow-start": 60 else: 0,
    collector =
      case mode
      of "escape": collectEscapedMetric
      of "slow-start": collectSlowMetric
      of "values": collectValueMetrics
      of "big": collectBigMetrics
      else: collectTcpMetric
  )
  exporter.run()

proc startTcpTestServer(mode: string; port: Port; dataDir: string;
    tls: seq[string] = @[]): Process =
  startProcess(getAppFilename(),
    args = @["--tcp-test-server", mode, $int(port), dataDir] & tls)

proc stopTcpTestServer(process: Process) =
  process.terminate()
  discard process.waitForExit(2000)
  process.close()

if paramCount() >= 4 and paramStr(1) == "--tcp-test-server":
  runTcpTestServer(paramStr(2), Port(parseInt(paramStr(3))), paramStr(4),
    commandLineParams()[4 .. ^1])
  quit(0)

let junit = startJunit("t_basic")

when not defined(promliteNoTls):
  proc makeCert(dir, name: string) =
    ## Self-signed certificate for 127.0.0.1 (it is its own CA).
    createDir(dir)
    let p = startProcess("openssl", args = ["req", "-x509", "-newkey", "ec",
      "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
      "-keyout", dir / (name & ".key"), "-out", dir / (name & ".crt"),
      "-subj", "/CN=" & name, "-days", "1",
      "-addext", "subjectAltName=IP:127.0.0.1"], options = {poUsePath})
    doAssert p.waitForExit() == 0
    p.close()

  proc tlsGet(port: Port; path, trustCa: string; clientCert = ""; clientKey = ""): string =
    ## One HTTPS request over bearssl_tls. Raises on a failed handshake (untrusted server, or a
    ## client the server refused) and on a connection that closes before any answer.
    let cfg = tlsClientConfig(readFile(trustCa),
      if clientCert.len > 0: readFile(clientCert) else: "",
      if clientKey.len > 0: readFile(clientKey) else: "")
    let t = newClientTls(cfg, "127.0.0.1", [])
    var sock = newSocket(buffered = false)
    defer: sock.close()
    sock.connect("127.0.0.1", port)
    var buf = newString(16 * 1024)
    var got: seq[byte]
    var requested = false
    var pending: seq[byte]          # received bytes the engine has not taken yet
    while true:
      if pending.len > 0:
        let taken = t.pushRecords(pending)
        pending = pending[taken .. ^1]
      t.flush()
      let records = t.pullRecords()
      if records.len > 0:
        sock.send(cast[string](records))
      t.checkPeer()
      if t.handshakeDone and not requested:
        requested = true
        let req = "GET " & path & " HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
        discard t.pushApp(req.toOpenArrayByte(0, req.high))
        continue
      t.pullApp(got)
      if pending.len > 0:
        continue
      if t.isClosed:
        break
      let n = sock.recv(buf[0].addr, buf.len)
      if n <= 0:
        break
      pending.add buf.toOpenArrayByte(0, n - 1)
    if got.len == 0:
      raise newException(IOError, "no answer: " & t.errorMessage)
    cast[string](got)

  proc waitForTls(port: Port; path, trustCa: string): string =
    for _ in 0 ..< 100:
      try:
        result = tlsGet(port, path, trustCa)
        if result.len > 0:
          return
      except CatchableError:
        sleep(50)
    raise newException(IOError, "test HTTPS server did not respond")

suite "MetricsBuilder":
  test "formats metrics with HELP, TYPE, and labels":
    var m = initMetricsBuilder()
    m.help("my_app_items_total", "Number of processed items")
    m.counter("my_app_items_total", 123)
    m.help("my_app_cache_ready", "Whether cache is ready")
    m.gauge("my_app_cache_ready", 1, labels = {"state": "warm"})
    check $m == "# HELP my_app_items_total Number of processed items\n" &
      "# TYPE my_app_items_total counter\n" &
      "my_app_items_total 123\n" &
      "# HELP my_app_cache_ready Whether cache is ready\n" &
      "# TYPE my_app_cache_ready gauge\n" &
      "my_app_cache_ready{state=\"warm\"} 1\n"

  test "escapes HELP and label values":
    check escapeHelp("a\\b\nc") == "a\\\\b\\nc"
    check escapeLabelValue("a\"b\\c\nd") == "a\\\"b\\\\c\\nd"

  test "validates metric and label names in strict mode":
    var m = initMetricsBuilder()
    expect ValueError:
      m.gauge("9bad", 1)
    expect ValueError:
      m.gauge("good_metric", 1, labels = {"bad-label": "x"})

  test "rejects invalid counter values and conflicting metric types":
    var m = initMetricsBuilder()
    expect ValueError:
      m.counter("negative_events_total", -1)
    expect ValueError:
      m.counter("negative_float_events_total", -0.5)
    m.gauge("same_metric_name", 1)
    expect ValueError:
      m.counter("same_metric_name", 2)

  test "allows invalid names when strict mode is disabled":
    var m = initMetricsBuilder(strictNames = false)
    m.gauge("9bad", -1.5, labels = {"bad-label": "x"})
    check $m == "# TYPE 9bad gauge\n9bad{bad-label=\"x\"} -1.5\n"

  test "emits Prometheus-compatible text format":
    var m = initMetricsBuilder()
    m.help("promlite_test_metric", "A test metric")
    m.gauge("promlite_test_metric", 42, labels = {"state": "ok"})
    m.help("promlite_test_events_total", "A test event counter")
    m.counter("promlite_test_events_total", 3'u64)
    check checkWithPromtool($m)

  test "formats Prometheus special float values":
    var m = initMetricsBuilder()
    m.help("special_positive_value", "Positive infinity")
    m.gauge("special_positive_value", Inf)
    m.help("special_negative_value", "Negative infinity")
    m.gauge("special_negative_value", -Inf)
    m.help("special_nan_value", "Not a number")
    m.gauge("special_nan_value", NaN)
    check ($m).contains("special_positive_value +Inf\n")
    check ($m).contains("special_negative_value -Inf\n")
    check ($m).contains("special_nan_value NaN\n")
    check checkWithPromtool($m)

  test "emits TYPE once for repeated samples":
    var m = initMetricsBuilder()
    m.gauge("repeat_samples", 1, labels = {"idx": "first"})
    m.gauge("repeat_samples", 2, labels = {"idx": "second"})
    let metrics = $m
    check metrics.count("# TYPE repeat_samples gauge\n") == 1
    check metrics.contains("repeat_samples{idx=\"first\"} 1\n")
    check metrics.contains("repeat_samples{idx=\"second\"} 2\n")

suite "Exporter disk cache":
  test "creates empty files for darkhttpd on startup":
    let dataDir = getTempDir() / "promlite-startup-files"
    removeDir(dataDir)
    let exporter = newExporter(dataDir = dataDir, collector = proc(m: var MetricsBuilder) = discard)
    exporter.ensureMetricsFile()
    check fileExists(dataDir / "metrics")
    check readFile(dataDir / "metrics") == ""
    check readFile(dataDir / "healthz") == "ok\n"
    removeDir(dataDir)

  test "refresh writes the next metrics file and records its path":
    let dataDir = getTempDir() / "promlite-refresh-file"
    removeDir(dataDir)
    let exporter = newExporter(dataDir = dataDir, forceGcAfterRefresh = false,
      collector = proc(m: var MetricsBuilder) =
        m.help("disk_metric", "Disk-backed refresh test metric")
        m.gauge("disk_metric", 1)
    )
    check exporter.refresh()
    check exporter.isReady()
    check exporter.cachedResponse().path == dataDir / "metrics"
    let metrics = readFile(dataDir / "metrics")
    check metrics.contains("disk_metric 1\n")
    check checkWithPromtool(metrics)
    removeDir(dataDir)

  test "refresh preserves the previous file on failure":
    let dataDir = getTempDir() / "promlite-refresh-failure"
    removeDir(dataDir)
    var fail = false
    var value = 1
    let exporter = newExporter(dataDir = dataDir, forceGcAfterRefresh = false,
      collector = proc(m: var MetricsBuilder) =
        m.gauge("partial_stream_metric", value)
        if fail:
          raise newException(ValueError, "boom after partial write")
    )
    check exporter.refresh()
    let first = readFile(dataDir / "metrics")
    value = 2
    fail = true
    check not exporter.refresh()
    let afterFailure = readFile(dataDir / "metrics")
    check afterFailure == first
    check afterFailure.contains("partial_stream_metric 1\n")
    check not afterFailure.contains("partial_stream_metric 2\n")
    removeDir(dataDir)

suite "HTTP serving":
  test "serves /healthz and /metrics over darkhttpd":
    let dataDir = getTempDir() / "promlite-http-plain"
    removeDir(dataDir)
    let port = freeTcpPort()
    let process = startTcpTestServer("plain", port, dataDir)
    try:
      let healthResponse = waitForHttp(port, "/healthz")
      check healthResponse.contains("HTTP/1.1 200 OK\r\n")
      check healthResponse.endsWith("ok\n")

      let metricsResponse = waitForHttp(port, "/metrics")
      check metricsResponse.contains("HTTP/1.1 200 OK\r\n")
      check metricsResponse.contains("Content-Type: text/plain; version=0.0.4; charset=utf-8\r\n")
      let metrics = responseBody(metricsResponse)
      check metrics.contains("tcp_metric 3\n")
      check checkWithPromtool(metrics)

      let headResponse = httpRequest(port, "/metrics", httpMethod = "HEAD")
      check headResponse.contains("HTTP/1.1 200 OK\r\n")
      check responseBody(headResponse).len == 0
    finally:
      stopTcpTestServer(process)
      removeDir(dataDir)

  test "stops on SIGTERM while no connection is open":
    let dataDir = getTempDir() / "promlite-sigterm"
    removeDir(dataDir)
    let port = freeTcpPort()
    let process = startTcpTestServer("plain", port, dataDir)
    try:
      discard waitForHttp(port, "/healthz")
      sleep(200)                  # the connection is closed and the server idles in select
      process.terminate()
      check process.waitForExit(5000) == 0
    finally:
      if process.running:
        process.kill()
      process.close()
      removeDir(dataDir)

  test "serves escaped HELP and labels over darkhttpd":
    let dataDir = getTempDir() / "promlite-http-escape"
    removeDir(dataDir)
    let port = freeTcpPort()
    let process = startTcpTestServer("escape", port, dataDir)
    try:
      let metricsResponse = waitForHttp(port, "/metrics")
      let metrics = responseBody(metricsResponse)
      check metrics.contains("# HELP escaped_metric slashes \\\\ and newline\\nok\n")
      check metrics.contains("quote=\"a\\\"b\"")
      check metrics.contains("slash=\"a\\\\b\"")
      check metrics.contains("line=\"a\\nb\"")
      check checkWithPromtool(metrics)
    finally:
      stopTcpTestServer(process)
      removeDir(dataDir)

  test "starts darkhttpd with an empty metrics file before slow refresh completes":
    let dataDir = getTempDir() / "promlite-http-slow"
    removeDir(dataDir)
    let port = freeTcpPort()
    let process = startTcpTestServer("slow-start", port, dataDir)
    try:
      let healthResponse = waitForHttp(port, "/healthz")
      check healthResponse.contains("HTTP/1.1 200 OK\r\n")
      check healthResponse.endsWith("ok\n")

      let warmingMetricsResponse = httpRequest(port, "/metrics")
      check warmingMetricsResponse.contains("HTTP/1.1 200 OK\r\n")
      check responseBody(warmingMetricsResponse).len == 0

      sleep(1800)
      let readyMetricsResponse = waitForHttp(port, "/metrics")
      check readyMetricsResponse.contains("HTTP/1.1 200 OK\r\n")
      check responseBody(readyMetricsResponse).contains("slow_start_metric 1\n")
    finally:
      stopTcpTestServer(process)
      removeDir(dataDir)

  test "serves exact metric values for gauges, counters, info, and labels":
    let dataDir = getTempDir() / "promlite-http-values"
    removeDir(dataDir)
    let port = freeTcpPort()
    let process = startTcpTestServer("values", port, dataDir)
    try:
      let metricsResponse = waitForHttp(port, "/metrics")
      check metricsResponse.contains("HTTP/1.1 200 OK\r\n")
      checkValueMetrics(responseBody(metricsResponse))
    finally:
      stopTcpTestServer(process)
      removeDir(dataDir)

  test "adds exporter self-metrics for refresh state":
    let dataDir = getTempDir() / "promlite-self-metrics"
    removeDir(dataDir)
    var fail = false
    let exporter = newExporter(dataDir = dataDir, forceGcAfterRefresh = false,
      collector = proc(m: var MetricsBuilder) =
        if fail:
          raise newException(ValueError, "boom")
        m.help("app_metric", "An application metric")
        m.gauge("app_metric", 1)
    )
    check exporter.refresh()
    fail = true
    check not exporter.refresh()
    fail = false
    check exporter.refresh()

    let metrics = readFile(dataDir / "metrics")
    check metrics.contains("promlite_cache_ready 1\n")
    check metrics.contains("promlite_refresh_failures_total 1\n")
    check checkWithPromtool(metrics)
    removeDir(dataDir)


when defined(promliteNoTls):
  suite "without TLS":
    test "a certificate cannot be configured, because TLS is not compiled in":
      expect ValueError:
        discard newExporter(tlsCertFile = "a.crt", tlsKeyFile = "a.key")

else:
  suite "TLS":
    test "serves /metrics and /healthz over HTTPS and refuses plain HTTP":
      let dataDir = getTempDir() / "promlite-tls"
      let certDir = getTempDir() / "promlite-tls-certs"
      removeDir(dataDir)
      removeDir(certDir)
      makeCert(certDir, "server")
      makeCert(certDir, "other")
      let port = freeTcpPort()
      let process = startTcpTestServer("plain", port, dataDir,
        @[certDir / "server.crt", certDir / "server.key"])
      try:
        let metricsResponse = waitForTls(port, "/metrics", certDir / "server.crt")
        check metricsResponse.contains("HTTP/1.1 200 OK\r\n")
        check responseBody(metricsResponse).contains("tcp_metric 3\n")
        let health = tlsGet(port, "/healthz", certDir / "server.crt")
        check health.endsWith("ok\n")
        # a client that does not trust the certificate must fail the handshake
        expect CatchableError:
          discard tlsGet(port, "/metrics", certDir / "other.crt")
        # plain HTTP must not get metrics from the TLS port
        let plain = try: httpRequest(port, "/metrics") except CatchableError: ""
        check not plain.contains("tcp_metric")
      finally:
        stopTcpTestServer(process)
        removeDir(dataDir)
        removeDir(certDir)

    test "requires a client certificate when a client CA is set":
      let dataDir = getTempDir() / "promlite-mtls"
      let certDir = getTempDir() / "promlite-mtls-certs"
      removeDir(dataDir)
      removeDir(certDir)
      makeCert(certDir, "server")
      makeCert(certDir, "client")
      makeCert(certDir, "stranger")
      let port = freeTcpPort()
      let process = startTcpTestServer("plain", port, dataDir,
        @[certDir / "server.crt", certDir / "server.key", certDir / "client.crt"])
      try:
        var ok = ""
        for _ in 0 ..< 100:
          try:
            ok = tlsGet(port, "/metrics", certDir / "server.crt",
              certDir / "client.crt", certDir / "client.key")
            break
          except CatchableError:
            sleep(50)
        check ok.contains("tcp_metric 3\n")
        expect CatchableError:
          let r = tlsGet(port, "/metrics", certDir / "server.crt")
          if r.len == 0: raise newException(IOError, "closed")
        expect CatchableError:
          let r = tlsGet(port, "/metrics", certDir / "server.crt",
            certDir / "stranger.crt", certDir / "stranger.key")
          if r.len == 0: raise newException(IOError, "closed")
      finally:
        stopTcpTestServer(process)
        removeDir(dataDir)
        removeDir(certDir)

    test "uses a renewed certificate for new connections without a restart":
      let dataDir = getTempDir() / "promlite-tls-reload"
      let certDir = getTempDir() / "promlite-tls-reload-certs"
      removeDir(dataDir)
      removeDir(certDir)
      makeCert(certDir, "first")
      makeCert(certDir, "second")
      copyFile(certDir / "first.crt", certDir / "live.crt")
      copyFile(certDir / "first.key", certDir / "live.key")
      let port = freeTcpPort()
      let process = startTcpTestServer("plain", port, dataDir,
        @[certDir / "live.crt", certDir / "live.key"])
      try:
        check waitForTls(port, "/healthz", certDir / "first.crt").endsWith("ok\n")
        sleep(1100) # file mtimes have a one second resolution
        copyFile(certDir / "second.key", certDir / "live.key")
        copyFile(certDir / "second.crt", certDir / "live.crt")
        # the server looks at the files when a connection arrives, at most once a second
        var renewed = false
        for _ in 0 ..< 40:
          try:
            discard tlsGet(port, "/healthz", certDir / "second.crt")
            renewed = true
            break
          except CatchableError:
            sleep(100)
        check renewed
        expect CatchableError:
          discard tlsGet(port, "/healthz", certDir / "first.crt")
      finally:
        stopTcpTestServer(process)
        removeDir(dataDir)
        removeDir(certDir)

    test "serves an answer of many records and the same bytes as plain HTTP":
      let dataDir = getTempDir() / "promlite-tls-big"
      let certDir = getTempDir() / "promlite-tls-big-certs"
      removeDir(dataDir)
      removeDir(certDir)
      makeCert(certDir, "server")
      let port = freeTcpPort()
      let process = startTcpTestServer("big", port, dataDir,
        @[certDir / "server.crt", certDir / "server.key"])
      try:
        let viaTls = responseBody(waitForTls(port, "/metrics", certDir / "server.crt"))
        check viaTls.len > 300_000
        check viaTls == readFile(dataDir / "metrics")
        check viaTls.contains("big_metric{index=\"5999\",padding=\"xxxxxxxxxxxxxxxxxxxx\"} 5999\n")
      finally:
        stopTcpTestServer(process)
        removeDir(dataDir)
        removeDir(certDir)

    test "stops on SIGTERM while no connection is open, with TLS":
      let dataDir = getTempDir() / "promlite-tls-sigterm"
      let certDir = getTempDir() / "promlite-tls-sigterm-certs"
      removeDir(dataDir)
      removeDir(certDir)
      makeCert(certDir, "server")
      let port = freeTcpPort()
      let process = startTcpTestServer("plain", port, dataDir,
        @[certDir / "server.crt", certDir / "server.key"])
      try:
        discard waitForTls(port, "/healthz", certDir / "server.crt")
        sleep(200)
        process.terminate()
        check process.waitForExit(5000) == 0
      finally:
        if process.running:
          process.kill()
        process.close()
        removeDir(dataDir)
        removeDir(certDir)

    test "rejects half-configured TLS":
      expect ValueError:
        discard newExporter(tlsCertFile = "a.crt")
      expect ValueError:
        discard newExporter(tlsClientCaFile = "ca.crt")

finishJunit(junit)
