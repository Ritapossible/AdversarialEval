"""Keep-alive relay for the Kaggle executor (run inside the notebook, after the executor cell).

ngrok closes a request when the upstream sends nothing for 5 minutes. A full 30-text batch
takes about 5 minutes on Kaggle's CPU, so this relay sits between ngrok and the unmodified
adapterexec: it forwards the request untouched and, while the executor is still scoring, sends
one space every 15 s. JSON readers ignore leading whitespace, so the body the node decodes is
exactly the executor's answer. Replies that come back within 10 s keep their real status code.

In the notebook (stop the running check-loop cell first):
    import urllib.request
    exec(urllib.request.urlopen("https://raw.githubusercontent.com/Ritapossible/AdversarialEval/main/deploy/kaggle/heartbeat_relay.py").read())
It uses the notebook's W, check, tunnel and the NGROK_AUTHTOKEN Kaggle secret (never printed).
"""
import json, re, subprocess, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = "http://127.0.0.1:8080/runnable"
RELAY_PORT = 8081
BEAT_SECONDS = 15
FAST_SECONDS = 10


_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # loopback: never via a proxy
LAST_ERROR = {}


def _forward(body, ctype, out):
    try:
        req = urllib.request.Request(UPSTREAM, body, {"Content-Type": ctype, "Content-Length": str(len(body))})
        with _direct.open(req, timeout=3600) as r:
            out["status"], out["body"] = r.status, r.read()
    except urllib.error.HTTPError as e:
        out["status"], out["body"] = e.code, e.read()
    except Exception as e:
        LAST_ERROR["e"] = repr(e)[:300]
        out["status"], out["body"] = 502, json.dumps({"error": "relay: " + repr(e)[:200]}).encode()


class _Relay(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        out = {}
        worker = threading.Thread(target=_forward, args=(body, self.headers.get("Content-Type", "application/json"), out), daemon=True)
        worker.start()
        worker.join(FAST_SECONDS)
        if not worker.is_alive():  # quick answer: pass it through as is
            self.send_response(out["status"])
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out["body"])))
            self.end_headers()
            self.wfile.write(out["body"])
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()

        def chunk(b):
            self.wfile.write(b"%x\r\n%s\r\n" % (len(b), b))
            self.wfile.flush()

        while worker.is_alive():
            chunk(b" ")
            worker.join(BEAT_SECONDS)
        chunk(out["body"])
        self.wfile.write(b"0\r\n\r\n")
        self.wfile.flush()

    def log_message(self, *args):
        pass


def start_relay(port=RELAY_PORT):
    srv = ThreadingHTTPServer(("127.0.0.1", port), _Relay)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


if __name__ == "__main__":  # python heartbeat_relay.py PORT  (how the notebook runs it)
    import sys
    srv = ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else RELAY_PORT), _Relay)
    print("relay listening on 127.0.0.1:%d ->" % srv.server_address[1], UPSTREAM, flush=True)
    srv.serve_forever()
elif "W" in globals() and "check" in globals():  # running inside the executor notebook
    try:
        relay = start_relay()
        print("relay on 127.0.0.1:%d ->" % RELAY_PORT, UPSTREAM)
    except OSError:  # an older relay holds the port: start this version on a free one
        relay = start_relay(0)
        RELAY_PORT = relay.server_address[1]
        print("relay on 127.0.0.1:%d ->" % RELAY_PORT, UPSTREAM)
    for _ in range(20):  # the executor serves one batch at a time, so a check can wait
        try:
            ok, d = check("http://127.0.0.1:%d/runnable" % RELAY_PORT); break
        except Exception as e:
            print("waiting for the executor:", str(e)[:100], LAST_ERROR.get("e", "")); time.sleep(10)
    print("relay local check", "PASS" if ok else "FAIL")
    try:
        tunnel.terminate(); tunnel.wait(20)  # free ngrok allows one agent at a time
    except Exception:
        pass
    time.sleep(3)
    from kaggle_secrets import UserSecretsClient
    token = UserSecretsClient().get_secret("NGROK_AUTHTOKEN")
    tunnel_log = open(f"{W}/ngrok-relay.log", "w")
    tunnel = subprocess.Popen([f"{W}/ngrok", "http", "127.0.0.1:%d" % RELAY_PORT, "--log", "stdout", "--authtoken", token],
                              stdout=tunnel_log, stderr=subprocess.STDOUT)
    del token
    url = None
    for _ in range(60):
        try:
            ts = requests.get("http://127.0.0.1:4040/api/tunnels", timeout=5).json()["tunnels"]
            url = next(t["public_url"] for t in ts if t["public_url"].startswith("https://"))
            break
        except Exception:
            time.sleep(2)
    if not url:
        raise SystemExit(re.sub(r"authtoken\S*", "", open(f"{W}/ngrok-relay.log").read()[-800:]))
    ok = False
    for _ in range(30):
        try:
            ok, d = check(url + "/runnable"); break
        except Exception as e:
            print("waiting for the tunnel:", str(e)[:100]); time.sleep(5)
    print("public check", "PASS" if ok else "FAIL")
    print("\nRUNNABLE URL:", url + "/runnable")
    for i in range(600):
        alive = executor.poll() is None and tunnel.poll() is None
        try:
            ok, _ = check(url + "/runnable"); status = "PASS" if ok else "FAIL"
        except Exception as e:
            status = "ERROR " + str(e)[:80]
        print(time.strftime("%H:%M:%S"), "processes", "up" if alive else "DOWN", "| relay public check", status, flush=True)
        time.sleep(60)
