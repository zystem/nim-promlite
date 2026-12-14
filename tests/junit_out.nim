## Writes the results of a test program as JUnit XML, next to the text for a person.
## The path is `build/junit/<name>.xml`, or the folder in the environment variable PROMLITE_JUNIT_DIR.
## `finishJunit` must run at the end of the test program: a file without it is not closed,
## and `tools/check_junit.nim` takes that as a failure.

import std/[os, streams, unittest]

proc junitPath*(name: string): string =
  getEnv("PROMLITE_JUNIT_DIR", "build" / "junit") / (name & ".xml")

proc startJunit*(name: string): JUnitOutputFormatter =
  let path = junitPath(name)
  createDir(parentDir(path))
  let stream = newFileStream(path, fmWrite)
  if stream.isNil:
    raise newException(IOError, "cannot write " & path)
  result = newJUnitOutputFormatter(stream)
  addOutputFormatter(result)

proc finishJunit*(formatter: JUnitOutputFormatter) =
  formatter.close()
