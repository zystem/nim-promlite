#!/usr/bin/env python3
"""Scrape a promlite HTTPS exporter with a real Prometheus (a Docker image) and check the result.

Usage: prometheus_check.py TEST_BINARY [JUNIT_XML]

TEST_BINARY is the built tests/t_basic (it can run as the exporter: `--tcp-test-server`). The
script makes test certificates with `openssl`, starts the exporter and a Prometheus container
(`--network host`), and reads the target state and query results from Prometheus' own HTTP API.
Every scenario is a test case in the JUnit XML file (default build/junit-prometheus/prometheus.xml).
Exit code 0 only when every scenario passed.
"""
import hashlib, json, os, pathlib, random, shutil, signal, socket, ssl, subprocess, sys, tempfile
import time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

IMAGE = os.environ.get(
    "PROMLITE_PROMETHEUS_IMAGE",
    "prom/prometheus:v2.51.0@sha256:5ccad477d0057e62a7cd1981ffcc43785ac10c5a35522dc207466ff7e7ec845f")


def free_port():
    """A free port below 32768 (the kernel's own range starts there)."""
    for _ in range(200):
        port = random.randrange(20000, 32000)
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("no free port")


def run(args, **kw):
    return subprocess.run(args, check=True, capture_output=True, **kw)


def make_ca(d):
    run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
         "-nodes", "-keyout", d / "ca.key", "-out", d / "ca.crt", "-subj", "/CN=promlite-test-ca",
         "-days", "1", "-addext", "basicConstraints=critical,CA:TRUE",
         "-addext", "keyUsage=critical,keyCertSign"])


def make_leaf(d, name, ca, usage):
    """A certificate for 127.0.0.1 signed by the CA in `ca` (a directory with ca.crt, ca.key)."""
    run(["openssl", "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
         "-nodes", "-keyout", d / f"{name}.key", "-out", d / f"{name}.csr", "-subj", f"/CN={name}"])
    ext = d / f"{name}.ext"
    ext.write_text(f"subjectAltName=IP:127.0.0.1,DNS:localhost\nextendedKeyUsage={usage}\n")
    run(["openssl", "x509", "-req", "-in", d / f"{name}.csr", "-CA", ca / "ca.crt", "-CAkey",
         ca / "ca.key", "-CAcreateserial", "-out", d / f"{name}.crt", "-days", "1",
         "-extfile", ext])
    for f in (f"{name}.key", f"{name}.crt"):
        (d / f).chmod(0o644)  # the container's user must read them; these are test files


class Exporter:
    def __init__(self, binary, d, mode, cert, key, client_ca=None):
        self.port = free_port()
        args = [binary, "--tcp-test-server", mode, str(self.port), str(d / "data"), str(cert), str(key)]
        if client_ca:
            args.append(str(client_ca))
        self.p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=1).close()
                return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("the exporter did not start")

    def stop(self):
        self.p.send_signal(signal.SIGTERM)
        try:
            rc = self.p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.p.kill()
            rc = "timeout"
        err = self.p.stderr.read().decode()
        self.p.stderr.close()
        return rc, err


class Prometheus:
    def __init__(self, d, name, scrape, exporter_port):
        """`scrape` is the text of the scrape job's settings (scheme, tls_config) in YAML."""
        self.port = free_port()
        self.name = f"promlite-check-{os.getpid()}-{name}"
        (d / "prometheus.yml").write_text(
            "global:\n  scrape_interval: 1s\n  scrape_timeout: 1s\n"
            "scrape_configs:\n  - job_name: promlite\n" + scrape +
            f"    static_configs:\n      - targets: ['127.0.0.1:{exporter_port}']\n")
        run(["docker", "run", "-d", "--rm", "--name", self.name, "--network", "host",
             "-v", f"{d}:/work:ro", IMAGE, "--config.file=/work/prometheus.yml",
             f"--web.listen-address=127.0.0.1:{self.port}", "--storage.tsdb.path=/tmp/tsdb"])

    def api(self, path, **query):
        url = f"http://127.0.0.1:{self.port}{path}?{urllib.parse.urlencode(query)}"
        with urllib.request.urlopen(url, timeout=5) as r:
            return json.load(r)["data"]

    def target(self, want_health, timeout=30):
        """The scrape target once its health is `want_health` (and it has been scraped)."""
        end = time.time() + timeout
        last = None
        while time.time() < end:
            try:
                targets = self.api("/api/v1/targets")["activeTargets"]
                if targets and targets[0]["health"] == want_health:
                    return targets[0]
                last = targets[0] if targets else None
            except Exception:
                pass
            time.sleep(0.5)
        raise AssertionError(f"target never became {want_health}; last state: {last}")

    def query(self, expr):
        return self.api("/api/v1/query", query=expr)["result"]

    def stop(self):
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)


def served_certificate_sha256(port, ca):
    ctx = ssl.create_default_context(cafile=str(ca))
    with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
        with ctx.wrap_socket(raw, server_hostname="127.0.0.1") as t:
            return hashlib.sha256(t.getpeercert(binary_form=True)).hexdigest()


def main():
    binary = pathlib.Path(sys.argv[1]).resolve()
    out = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else "build/junit-prometheus/prometheus.xml")
    root = pathlib.Path(tempfile.mkdtemp(prefix="promlite-prom-"))
    root.chmod(0o755)
    make_ca(root)
    other = root / "other"
    other.mkdir()
    make_ca(other)
    make_leaf(root, "server", root, "serverAuth")
    make_leaf(root, "client", root, "clientAuth")
    results = []  # (name, seconds, failure text or None, note)

    def case(name, fn):
        t0 = time.time()
        try:
            note = fn()
            results.append((name, time.time() - t0, None, note))
        except Exception as e:
            results.append((name, time.time() - t0, f"{type(e).__name__}: {e}", None))

    CA = "      ca_file: /work/ca.crt\n"
    TLS = "    scheme: https\n    tls_config:\n" + CA

    def scenario(name, mode, scrape, check, client_ca=False, exporter_hook=None):
        def body():
            d = root / name
            d.mkdir()
            d.chmod(0o755)
            ex = Exporter(binary, d, mode, root / "server.crt", root / "server.key",
                          root / "ca.crt" if client_ca else None)
            prom = Prometheus(root, name, scrape, ex.port)
            try:
                note = check(prom, ex)
            finally:
                prom.stop()
                rc, err = ex.stop()
            assert rc == 0, f"the exporter stopped with {rc}: {err[-500:]}"
            return note
        case(name, body)

    def up_with_metric(prom, ex):
        t = prom.target("up")
        assert t["lastError"] == "", t["lastError"]
        r = prom.query("tcp_metric")
        assert r and r[0]["value"][1] == "3", r

    def up_with_big(prom, ex):
        prom.target("up")
        deadline = time.time() + 20
        while time.time() < deadline:
            r = prom.query("count(big_metric)")
            if r and r[0]["value"][1] == "6000":
                return
            time.sleep(0.5)
        raise AssertionError(f"count(big_metric) was {r}")

    def down_with(word):
        def check(prom, ex):
            t = prom.target("down")
            assert word in t["lastError"].lower(), t["lastError"]
            return "lastError: " + t["lastError"]
        return check

    scenario("https-trusted-ca", "plain", TLS, up_with_metric)
    scenario("https-answer-of-many-records", "big", TLS, up_with_big)
    scenario("https-untrusted-ca-refused", "plain",
             "    scheme: https\n    tls_config:\n      ca_file: /work/other/ca.crt\n",
             down_with("certificate"))
    scenario("plain-http-to-https-port-refused", "plain", "", down_with("http"))
    mtls = TLS + "      cert_file: /work/client.crt\n      key_file: /work/client.key\n"
    scenario("mtls-with-client-certificate", "plain", mtls, up_with_metric, client_ca=True)
    scenario("mtls-without-client-certificate-refused", "plain", TLS,
             lambda prom, ex: "lastError: " + prom.target("down")["lastError"], client_ca=True)

    def renewal(prom, ex):
        prom.target("up")
        before = served_certificate_sha256(ex.port, root / "ca.crt")
        d = root / "renewal"
        make_leaf(d, "server", root, "serverAuth")      # a new certificate, same CA
        shutil.copy(d / "server.crt", root / "server.crt")
        shutil.copy(d / "server.key", root / "server.key")
        (root / "server.crt").chmod(0o644)
        (root / "server.key").chmod(0o644)
        end = time.time() + 20
        while time.time() < end:
            time.sleep(1.1)   # the exporter looks at the files at most once a second
            if served_certificate_sha256(ex.port, root / "ca.crt") != before:
                break
        else:
            raise AssertionError("the renewed certificate was never served")
        scraped_at = prom.target("up")["lastScrape"]
        time.sleep(3)
        t = prom.target("up")
        assert t["lastScrape"] != scraped_at and t["lastError"] == "", t
    (root / "renewal").mkdir()
    scenario("certificate-renewal-while-scraped", "plain", TLS, renewal)

    suite = ET.Element("testsuites")
    ts = ET.SubElement(suite, "testsuite", name="prometheus")
    for name, secs, failure, _ in results:
        tc = ET.SubElement(ts, "testcase", name=name, classname="prometheus", time=f"{secs:.2f}")
        if failure:
            ET.SubElement(tc, "failure", message=failure)
    out.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(suite).write(out, encoding="utf-8", xml_declaration=True)
    for name, secs, failure, note in results:
        print(("PASS " if failure is None else "FAIL ") + name + ("" if failure is None else ": " + failure))
        if note:
            print("     " + note)
    shutil.rmtree(root, ignore_errors=True)
    sys.exit(1 if any(r[2] for r in results) else 0)


if __name__ == "__main__":
    main()
