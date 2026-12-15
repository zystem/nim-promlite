## Reads JUnit XML files that the tests wrote and decides from the parsed elements.
## Usage: check_junit FILE...   (exit 0 only when every file is closed, has tests,
## and has no failure, error or skipped test)

import std/[xmltree, xmlparser]

type Summary* = object
  tests*, failures*, errors*, skipped*: int
  details*: seq[string]   ## "suite / test: message" of every failed or errored test case

proc summarize*(xml: string): Summary =
  ## Raises XmlError / ValueError when the text is not a complete report.
  let root = parseXml(xml)
  if root.tag != "testsuites":
    raise newException(ValueError, "root element is <" & root.tag & ">, not <testsuites>")
  for suite in root.findAll("testsuite"):
    for tc in suite.findAll("testcase"):
      inc result.tests
      for kind in ["failure", "error"]:
        let e = tc.child(kind)
        if e != nil:
          if kind == "failure": inc result.failures else: inc result.errors
          let msg = if e.attr("message").len > 0: e.attr("message") else: e.innerText
          result.details.add(suite.attr("name") & " / " & tc.attr("name") & ": " & msg)
      if tc.child("skipped") != nil: inc result.skipped

proc problems*(s: Summary): seq[string] =
  if s.tests == 0: result.add("no test cases")
  if s.failures > 0: result.add($s.failures & " failed")
  if s.errors > 0: result.add($s.errors & " with an error")
  if s.skipped > 0: result.add($s.skipped & " skipped (a test is never skipped)")

when isMainModule:
  import std/[os, strutils]
  if paramCount() == 0:
    stderr.writeLine "usage: check_junit FILE..."
    quit(2)
  var bad = false
  for i in 1 .. paramCount():
    let path = paramStr(i)
    var found: seq[string]
    var s: Summary
    try:
      s = summarize(readFile(path))
      found = problems(s)
    except CatchableError as e:
      found = @["cannot use the file: " & e.msg.splitLines()[0]]
    if found.len == 0:
      echo path, ": ", s.tests, " tests, all passed"
    else:
      bad = true
      echo path, ": ", found.join("; ")
      for d in s.details:
        echo "  ", d
  quit(if bad: 1 else: 0)
