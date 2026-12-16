/* libFuzzer target: the HTTP request path of the vendored darkhttpd.

   It calls process_request(), the function the server calls for every request it has read, with
   the same options promlite starts darkhttpd with (see startServer in src/promlite.nim). The reply
   is built but never sent: no socket is used. The data directory holds a "metrics" file and a
   "healthz" file, so GET /metrics and GET /healthz take the file path too.

   There is no invariant to check on the parser itself: the target fails on a crash, a memory error
   (AddressSanitizer) or undefined behaviour (UBSan). That is the weak form of a fuzz target; the
   reply code is checked to be one that process_request sets. */
#define main promlite_darkhttpd_main
#include "../../src/promlite/vendor/darkhttpd.c"
#undef main

#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>

int LLVMFuzzerInitialize(int *argc, char ***argv) {
    (void)argc;
    (void)argv;
    char dir[] = "/tmp/promlite-fuzz-XXXXXX";
    if (mkdtemp(dir) == NULL) { perror("mkdtemp"); exit(1); }
    char path[64];
    FILE *f;
    snprintf(path, sizeof path, "%s/metrics", dir);
    f = fopen(path, "w"); if (f == NULL) exit(1);
    fputs("# TYPE up gauge\nup 1\n", f); fclose(f);
    snprintf(path, sizeof path, "%s/healthz", dir);
    f = fopen(path, "w"); if (f == NULL) exit(1);
    fputs("ok\n", f); fclose(f);

    char *args[] = {
        "promlite-fuzz", dir, "--addr", "127.0.0.1", "--port", "0", "--no-listing",
        "--no-keepalive", "--default-mimetype", "text/plain; version=0.0.4; charset=utf-8",
        "--header", "Cache-Control: no-store"
    };
    /* The same order as main() in darkhttpd.c. */
    parse_default_extension_map();
    parse_commandline((int)(sizeof args / sizeof args[0]), args);
    sort_mime_map();
    xasprintf(&keep_alive_field, "Keep-Alive: timeout=%d\r\n", timeout_secs);
    server_hdr = xstrdup("");
    now = time(NULL);
    return 0;
}

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    if (size > MAX_REQUEST_LENGTH) return 0;
    struct connection *conn = new_connection();
    conn->request = xmalloc(size + 1);
    if (size > 0) memcpy(conn->request, data, size);
    conn->request[size] = 0;
    conn->request_length = size;
    process_request(conn);
    if (conn->http_code < 200 || conn->http_code > 599) abort();
    free_connection(conn);
    free(conn);
    return 0;
}
