# Architecture

How `promlite` is built, for a reader who will change it or must judge it. An explanation page.
Written 2026-12-17 from the source of 0.3.1.

## The idea

A small exporter does not answer a scrape by collecting. A **collector** (the application's
function) runs on a timer, writes the whole answer to a file, and replaces the old file in one
step. The HTTP server only serves that file. A slow or failing source cannot make a scrape slow,
and a failed collection leaves the last good snapshot in place.

## Parts

```
 application            promlite (Nim)                          darkhttpd (C, vendored)
 ──────────             ──────────────                          ───────────────────────
 collector(builder) ──► MetricsBuilder: names, labels,
                        escaping, TYPE/HELP checks
                              │ text
                              ▼
                        refresh: write <dataDir>/metrics.tmp,
                        moveFile → <dataDir>/metrics  ───────►  GET /metrics  serves the file
                        (+ self metrics, healthz file)          GET /healthz  serves "ok"
                                                                       ▲
                        tlsglue.nim ── promlite_tls_* hooks ───────────┘ (when TLS is on)
                        nim-bearssl-tls (BearSSL)
```

| Part | Where | Job |
|---|---|---|
| Metrics builder | `src/promlite.nim` | Builds the Prometheus text. Checks metric and label names (`strictNames`, on by default), escapes HELP and label values, refuses a negative counter and two TYPE lines for one name. |
| Exporter | `src/promlite.nim` | Holds the settings, the refresh loop (a thread when `refreshIntervalSeconds > 0`) and the cached snapshot (under a lock). `refresh` writes a temporary file and renames it over `metrics`, so a reader never sees half a file. |
| HTTP server | `src/promlite/vendor/` | darkhttpd 1.17 (`darkhttpd/1.17.from.git`), compiled into the program: `darkhttpd_promlite.c` renames its `main` and includes `darkhttpd.c`. One thread, one event loop. Started with no listing and no keep-alive. |
| TLS layer | `src/promlite/tlsglue.nim` | Gives the C server a small set of functions (`promlite_tls_open`, `_read`, `_write`, `_free`, ...) that run TLS 1.2 and 1.3 with BearSSL, driven from the same loop. Reloads changed certificate files at most once a second. Left out by `-d:promliteNoTls`. |

## Threads

One thread runs the HTTP loop. When a refresh interval is set, a second thread runs the
collector. They share the exporter's cached state under a lock, and the metrics file by the
rename. The package needs `--threads:on`.

## Files

Everything is under `dataDir` (default `/data`): `metrics` (the snapshot), `healthz`, and a
temporary file while a refresh writes. The server serves this directory only.

## Interfaces

The Nim API (`newExporter`, `setCollector`, `refresh`, `start`/`run`, the builder procedures)
and the two HTTP paths are described in the [README](../README.md). The HTTP server is not part
of the API.

## Build

`nimble install` (a source package). The C file is built by the Nim compiler with the user's
compiler flags. CI builds with Nim 2.2.12 and 2.4.0, with `-d:promliteNoTls`, and with
AddressSanitizer and UBSan.

## Limits that follow from the design

- One server thread: a slow client can use up one of the connections for the idle timeout (30 s
  in darkhttpd). Not tested under load.
- The snapshot is the whole answer: its size is the memory and disk of the collector's output.
- No authentication: who can reach the port can read the metrics (see
  [SECURITY-MODEL.md](SECURITY-MODEL.md)).
