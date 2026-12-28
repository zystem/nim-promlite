## TLS for the vendored HTTP server. The C core (darkhttpd.c) moves plaintext through the
## `promlite_tls_*` procs below; they drive a bearssl_tls `TlsConn` over the connection's
## non-blocking socket. Everything here runs in the thread of the HTTP server and keeps its
## state in thread variables.

import std/[os, posix, times]
import bearssl_tls

const
  WantRead = -1.cint
  WantWrite = -2.cint
  Failed = -3.cint

type
  Session = ref object
    tls: TlsConn
    fd: cint
    outBuf: seq[byte]       # records for the network
    outOff: int
    rawIn: seq[byte]        # bytes from the network the engine has not taken yet
    rawOff: int
    inApp: seq[byte]        # plaintext not yet handed to the C side
    inOff: int
    failed: bool

  FileStamp = tuple[cert, key, ca: times.Time]

  Files* = object
    cert*, key*, clientCa*: string

var
  files {.threadvar.}: Files
  config {.threadvar.}: TlsConfig
  active {.threadvar.}: bool
  loaded {.threadvar.}: FileStamp   ## stamps of the files the config was built from
  tried {.threadvar.}: FileStamp    ## stamps of the last attempt (failed or not)
  lastCheck {.threadvar.}: int64

proc stamp(f: Files): FileStamp =
  result.cert = getLastModificationTime(f.cert)
  result.key = getLastModificationTime(f.key)
  if f.clientCa.len > 0:
    result.ca = getLastModificationTime(f.clientCa)

proc build*(f: Files): TlsConfig =
  ## Reads the files and makes a configuration. Raises when a file is missing or not valid.
  tlsServerConfig(readFile(f.cert), readFile(f.key),
    if f.clientCa.len > 0: readFile(f.clientCa) else: "")

proc tlsInit*(f: Files) =
  ## Called once, in the thread of the HTTP server.
  files = f
  config = build(f)
  loaded = stamp(f)
  tried = loaded
  lastCheck = getTime().toUnix
  active = true

proc tlsShutdown*() =
  ## Called in the thread of the HTTP server when its loop has ended: lets go of what the
  ## thread variables hold (a thread's variables are not destroyed when it ends).
  active = false
  config = nil
  files = Files()
  loaded = default(FileStamp)
  tried = default(FileStamp)

proc maybeReload() =
  ## At most once a second: when a file changed, build a new configuration for the connections
  ## to come. Connections that exist keep the one they have. A configuration that cannot be
  ## built (a certificate renewed before its key, say) is reported and the old one stays; the
  ## next change of a file is tried again.
  let nowSec = getTime().toUnix
  if nowSec == lastCheck:
    return
  lastCheck = nowSec
  try:
    let st = stamp(files)
    if st == tried:
      return
    tried = st
    config = build(files)
    loaded = st
  except CatchableError as e:
    stderr.writeLine "promlite: TLS files not reloaded, keeping the old certificate: " & e.msg

var bestEffortFailures {.threadvar.}: int

proc noteBestEffortFailure() =
  ## An alert or close_notify that the socket would not take. The connection is ending anyway and
  ## no exception may leave a C callback, so the failure is counted (per thread), not raised.
  inc bestEffortFailures

proc bestEffortFailureCount*(): int =
  ## How many alerts or close_notify messages could not be sent in this thread.
  bestEffortFailures

proc isBlocked(s: Session): bool = s.outOff < s.outBuf.len

proc sendOut(s: Session) =
  ## Sends the records the engine has, as far as the socket takes them.
  while true:
    if s.outOff >= s.outBuf.len:
      s.tls.flush()
      s.outBuf = s.tls.pullRecords()
      s.outOff = 0
      if s.outBuf.len == 0:
        return
    while s.outOff < s.outBuf.len:
      let n = posix.send(SocketHandle(s.fd), s.outBuf[s.outOff].addr, s.outBuf.len - s.outOff,
        MSG_NOSIGNAL)
      if n < 0:
        let e = errno
        if e == EINTR:
          continue
        if e == EAGAIN or e == EWOULDBLOCK:
          return
        raise newException(IOError, "send failed: " & $strerror(e))
      s.outOff += n

proc pumpNet(s: Session): cint =
  ## One step with the network: gives the engine what it can take, or reads more.
  ## 0: progress was made; otherwise what to wait for.
  if s.rawOff < s.rawIn.len:
    let taken = s.tls.pushRecords(s.rawIn.toOpenArray(s.rawOff, s.rawIn.high))
    s.rawOff += taken
    if s.rawOff >= s.rawIn.len:
      s.rawIn.setLen(0)
      s.rawOff = 0
    if taken > 0:
      return 0
    return if s.isBlocked: WantWrite else: Failed
  var buf: array[16384, byte]
  let n = posix.recv(SocketHandle(s.fd), buf[0].addr, buf.len, 0)
  if n > 0:
    s.rawIn = @(buf.toOpenArray(0, n - 1))
    s.rawOff = 0
    return 0
  if n == 0:
    return Failed       # the peer closed without close_notify
  let e = errno
  if e == EINTR:
    return 0
  if e == EAGAIN or e == EWOULDBLOCK:
    return if s.isBlocked: WantWrite else: WantRead
  Failed

proc fail(s: Session): cint =
  s.failed = true
  try: s.sendOut()            # an alert, if the engine has one
  except CatchableError: noteBestEffortFailure()
  Failed

proc enabled(): cint {.exportc: "promlite_tls_enabled", cdecl.} =
  cint(active)

proc open(fd: cint): pointer {.exportc: "promlite_tls_open", cdecl.} =
  try:
    maybeReload()
    let s = Session(tls: newServerTls(config, []), fd: fd)
    GC_ref(s)
    result = cast[pointer](s)
  except CatchableError:
    result = nil

proc read(h: pointer; buf: pointer; len: cint): cint {.exportc: "promlite_tls_read", cdecl.} =
  let s = cast[Session](h)
  if s.failed:
    return Failed
  try:
    while true:
      s.sendOut()
      s.tls.checkPeer()
      if s.inOff >= s.inApp.len:
        s.inApp.setLen(0)
        s.inOff = 0
        s.tls.pullApp(s.inApp)
      if s.inOff < s.inApp.len:
        let n = min(int(len), s.inApp.len - s.inOff)
        copyMem(buf, s.inApp[s.inOff].addr, n)
        s.inOff += n
        return cint(n)
      if s.tls.isClosed:
        return 0
      let r = s.pumpNet()
      if r != 0:
        if r == Failed:
          return s.fail()
        return r
  except CatchableError:
    return s.fail()

proc write(h: pointer; buf: pointer; len: cint): cint {.exportc: "promlite_tls_write", cdecl.} =
  let s = cast[Session](h)
  if s.failed:
    return Failed
  try:
    while true:
      s.sendOut()
      if s.isBlocked:
        return WantWrite              # do not queue more while records wait
      s.tls.checkPeer()
      if s.tls.handshakeDone:
        let n = s.tls.pushApp(cast[ptr UncheckedArray[byte]](buf).toOpenArray(0, int(len) - 1))
        if n > 0:
          s.sendOut()
          return cint(n)
        s.sendOut()
        if s.isBlocked:
          return WantWrite
        return Failed
      let r = s.pumpNet()
      if r != 0:
        if r == Failed:
          return s.fail()
        return r
  except CatchableError:
    return s.fail()

proc unsent(h: pointer): cint {.exportc: "promlite_tls_unsent", cdecl.} =
  ## Bytes of records not yet sent.
  let s = cast[Session](h)
  if s.failed:
    return 0
  try:
    s.sendOut()
    return cint(s.outBuf.len - s.outOff)
  except CatchableError:
    discard s.fail()
    return 0

proc flushOut(h: pointer): cint {.exportc: "promlite_tls_flush", cdecl.} =
  ## 0: all sent; WantWrite: wait for the socket; Failed.
  let s = cast[Session](h)
  if s.failed:
    return Failed
  try:
    s.sendOut()
    return if s.isBlocked: WantWrite else: 0
  except CatchableError:
    return s.fail()

proc release(h: pointer) {.exportc: "promlite_tls_free", cdecl.} =
  let s = cast[Session](h)
  if not s.failed:
    try:
      s.tls.close()
      s.sendOut()             # close_notify, if the socket takes it now
    except CatchableError:
      noteBestEffortFailure()
  GC_unref(s)
