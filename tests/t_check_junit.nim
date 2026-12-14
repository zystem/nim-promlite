import std/[strutils, unittest]
import junit_out
import ../tools/check_junit

const good = """<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
	<testsuite name="a">
		<testcase name="x" classname="a" time="0.1">
		</testcase>
		<testcase name="y" classname="a" time="0.1">
		</testcase>
	</testsuite>
</testsuites>
"""

let junit = startJunit("t_check_junit")

suite "check_junit":
  test "counts passed tests":
    let s = summarize(good)
    check s.tests == 2
    check problems(s).len == 0

  test "a failure, an error and a skip are problems":
    let xml = good.replace("<testcase name=\"x\" classname=\"a\" time=\"0.1\">\n",
      "<testcase name=\"x\" classname=\"a\" time=\"0.1\">\n<failure message=\"m\"/>\n")
    let s = summarize(xml)
    check s.failures == 1
    check problems(s) == @["1 failed"]
    let e = summarize("<testsuites><testsuite name=\"a\"><testcase name=\"x\"><error/></testcase></testsuite></testsuites>")
    check problems(e) == @["1 with an error"]
    let k = summarize("<testsuites><testsuite name=\"a\"><testcase name=\"x\"><skipped/></testcase></testsuite></testsuites>")
    check problems(k).len == 1

  test "a report with no test is a problem":
    check problems(summarize("<testsuites></testsuites>")) == @["no test cases"]

  test "a report that was not closed is refused":
    expect CatchableError:
      discard summarize(good[0 ..< good.len - 14])

  test "a report of another kind is refused":
    expect ValueError:
      discard summarize("<html></html>")

finishJunit(junit)
