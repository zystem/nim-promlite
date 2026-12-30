## Tests of the TLS glue without the HTTP server: the glue is included, so its private procs
## (`open`, `read`, `release`) can be called the way the C core calls them, over a socket pair.
## They check `bestEffortFailureCount`: an alert or close_notify that the socket would not take
## is counted, and a send that works is not.
##
## Not built with -d:promliteNoTls (there is no glue then). Needs openssl, like t_basic.

import std/unittest
import std/osproc
include promlite/tlsglue      # imports os, posix and bearssl_tls itself
import junit_out

proc makeCert(dir: string) =
  createDir(dir)
  let p = startProcess("openssl", args = ["req", "-x509", "-newkey", "ec",
    "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
    "-keyout", dir / "server.key", "-out", dir / "server.crt",
    "-subj", "/CN=server", "-days", "1",
    "-addext", "subjectAltName=IP:127.0.0.1"], options = {poUsePath})
  doAssert p.waitForExit() == 0
  p.close()

type Pair = object
  server, client: cint
  session: pointer
  tls: TlsConn          ## the client side, driven by hand

proc nonBlocking(fd: cint) =
  doAssert fcntl(fd, F_SETFL, fcntl(fd, F_GETFL) or O_NONBLOCK) == 0

proc clientStep(p: Pair) =
  ## Moves records from the client engine to the socket and back, as far as they go now.
  p.tls.flush()
  let records = p.tls.pullRecords()
  if records.len > 0:
    doAssert posix.send(SocketHandle(p.client), records[0].unsafeAddr, records.len,
      MSG_NOSIGNAL) == records.len
  var buf: array[16384, byte]
  let n = posix.recv(SocketHandle(p.client), buf[0].addr, buf.len, 0)
  if n > 0:
    discard p.tls.pushRecords(buf.toOpenArray(0, n - 1))

proc connect(certDir: string): Pair =
  ## A server session and a client engine that finished the handshake with it.
  var fds: array[2, cint]
  doAssert socketpair(AF_UNIX, SOCK_STREAM, 0, fds) == 0
  result.server = fds[0]
  result.client = fds[1]
  nonBlocking(result.server)
  nonBlocking(result.client)
  result.session = open(result.server)
  doAssert result.session != nil
  result.tls = newClientTls(tlsClientConfig(readFile(certDir / "server.crt")), "127.0.0.1", [])
  var buf: array[16, byte]
  for _ in 0 ..< 200:
    if result.tls.handshakeDone and cast[Session](result.session).tls.handshakeDone:
      return
    result.clientStep()
    discard read(result.session, buf[0].addr, cint(buf.len))     # drives the server side
  doAssert false, "the handshake did not finish"

let junit = startJunit("t_tlsglue")

suite "best-effort sends of the TLS glue":
  let certDir = getTempDir() / "promlite-tlsglue-certs"
  makeCert(certDir)
  tlsInit(Files(cert: certDir / "server.crt", key: certDir / "server.key"))

  test "close_notify that the peer takes is not counted":
    let before = bestEffortFailureCount()
    let p = connect(certDir)
    release(p.session)
    check bestEffortFailureCount() == before
    discard posix.close(p.server)
    discard posix.close(p.client)

  test "close_notify that the socket refuses is counted":
    let before = bestEffortFailureCount()
    let p = connect(certDir)
    discard posix.close(p.client)           # the peer is gone: send gives EPIPE
    release(p.session)
    check bestEffortFailureCount() == before + 1
    discard posix.close(p.server)

  test "an alert that the socket refuses is counted":
    let before = bestEffortFailureCount()
    let p = connect(certDir)
    let junk = "this is not a TLS record, and the peer is gone\r\n"
    doAssert posix.send(SocketHandle(p.client), junk[0].unsafeAddr, junk.len, MSG_NOSIGNAL) ==
      junk.len
    discard posix.close(p.client)
    var buf: array[64, byte]
    check read(p.session, buf[0].addr, cint(buf.len)) == Failed
    check bestEffortFailureCount() > before
    release(p.session)
    discard posix.close(p.server)

  removeDir(certDir)

finishJunit(junit)
