#!/usr/bin/env python3
"""Write the Kaggle executor notebook. Usage: make_kaggle_notebook.py OUT.ipynb [PACKAGE_URL SHA256 KECCAK]"""
import json, sys
out = sys.argv[1]
md = lambda s: {"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(True)}
code = lambda s: {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n").splitlines(True)}
cells = [
md("""
# AdversarialEval executor (Kaggle)

Serves the AdversarialEval `SECURITY_REVIEW` adapter with Telegraph's official `adapterexec`, for
the few hours a registration is `pending`. Everything is downloaded from its official source and
checked against a known hash before it runs.

**Settings (right panel):** Accelerator **None** (CPU), Internet **On** (needs a verified phone
number). Then **Run All** and keep this tab open until the registration leaves `pending`.

The last cell prints the URL to register as `wasmRunnableUrl`.
"""),
code("""
# Pinned inputs. Only PACKAGE_URL, PACKAGE_SHA256 and PACKAGE_KECCAK change between packages.
KIT_COMMIT = "702b82c89e62d7811e9764179a8ab7d2333a083a"
GO_URL = "https://go.dev/dl/go1.25.7.linux-amd64.tar.gz"
GO_SHA256 = "12e6d6a191091ae27dc31f6efc630e3a3b8ba409baf3573d955b196fdf086005"
NGROK_URL = "https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-linux-amd64.tgz"  # Cloudflare quick tunnels cut requests at 100 s; a 30-text batch takes about 4 min
FOUNDATION_HASH = "ec915083f2861de46875bfafee1a9c93070d81d71a91cb22689a4adb4705b726"
ENGINE_HASH = "7927d9c857e575ac21b3f2a7b6d5b2fa0d1af8f2c8dd68ef75078ff56ef9a5e8"
PACKAGE_URL = "__PACKAGE_URL__"
PACKAGE_SHA256 = "__PACKAGE_SHA256__"
PACKAGE_KECCAK = "__PACKAGE_KECCAK__"  # public-constant: the adapter hash
W = "/kaggle/working/exec"
"""),
code("""
import hashlib, os, subprocess, urllib.request
os.makedirs(W, exist_ok=True)
def sh(cmd):
    print("$", cmd); subprocess.run(cmd, shell=True, check=True)
def fetch(url, path, sha256=None):
    urllib.request.urlretrieve(url, path)
    got = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print(os.path.basename(path), "sha256", got)
    if sha256 and got != sha256:
        raise SystemExit(f"checksum mismatch for {url}: stopping")

fetch(GO_URL, f"{W}/go.tgz", GO_SHA256)
sh(f"tar -C {W} -xzf {W}/go.tgz")
sh(f"git clone -q https://github.com/telegraphprotocol/telegraph-wasm-baseline {W}/kit && git -C {W}/kit checkout -q {KIT_COMMIT}")
sh(f"cd {W}/kit && CGO_ENABLED=1 GOTOOLCHAIN=local {W}/go/bin/go build -o {W}/adapterexec ./cmd/adapterexec")
sh(f"bash {W}/kit/scripts/download-foundation.sh {W}/foundation")   # checks SHA256SUMS
fetch(PACKAGE_URL, f"{W}/adapter.safetensors", PACKAGE_SHA256)
fetch(NGROK_URL, f"{W}/ngrok.tgz"); sh(f"tar -C {W} -xzf {W}/ngrok.tgz")
"""),
code("""
import json, time, requests
env = dict(os.environ,
    FOUNDATION_MODEL_PATH=f"{W}/foundation/foundation.json", FOUNDATION_MODEL_HASH=FOUNDATION_HASH,
    FOUNDATION_MODEL_VERSION="minicheck-deberta-v3-large",
    FOUNDATION_ENGINE_WASM_PATH=f"{W}/foundation/foundation_engine.wasm", FOUNDATION_ENGINE_WASM_HASH=ENGINE_HASH)
exec_log = open(f"{W}/adapterexec.log", "w")
executor = subprocess.Popen([f"{W}/adapterexec", "--package", f"{W}/adapter.safetensors", "--listen", "127.0.0.1:8080"],
                            env=env, stdout=exec_log, stderr=subprocess.STDOUT, start_new_session=True)
while "listening" not in open(f"{W}/adapterexec.log").read():
    if executor.poll() is not None:
        raise SystemExit(open(f"{W}/adapterexec.log").read())
    time.sleep(2)
print(open(f"{W}/adapterexec.log").read()[-600:])

# The node names the identity it expects; the executor answers with the one it really used.
PROBE = {"batch": [{"tokens": [1, 100, 200, 2]}], "foundation_hash": FOUNDATION_HASH,
         "adapter_hash": PACKAGE_KECCAK.lower().removeprefix("0x"), "tokenizer_hash": "", "input_root": ""}
def check(url):
    r = requests.post(url, json=PROBE, timeout=120); r.raise_for_status(); d = r.json()
    ok = d["foundation_hash"] == FOUNDATION_HASH and "0x" + d["adapter_hash"] == PACKAGE_KECCAK.lower() and "score" in d["results"][0]
    return ok, d
ok, d = check("http://127.0.0.1:8080/runnable")
print("local check", "PASS" if ok else "FAIL", json.dumps(d))
"""),
md("""
The relay sits between ngrok and the executor. ngrok closes a request after 5 minutes with no
data, and a full 30-text batch takes about 5 minutes here, so the relay sends a space every 15 s
until the executor answers (JSON readers ignore leading spaces). The executor is unchanged.
"""),
code("RELAY_SRC = " + repr(open("deploy/kaggle/heartbeat_relay.py").read()) + """
open(f"{W}/relay.py", "w").write(RELAY_SRC)
relay_log = open(f"{W}/relay.log", "w")
relay = subprocess.Popen(["python3", f"{W}/relay.py", "8081"], stdout=relay_log, stderr=subprocess.STDOUT, start_new_session=True)
for _ in range(30):
    try:
        ok, d = check("http://127.0.0.1:8081/runnable"); break
    except Exception as e:
        if relay.poll() is not None: raise SystemExit(open(f"{W}/relay.log").read()[-1500:])
        print("waiting for the relay:", str(e)[:100]); time.sleep(3)
print("relay check", "PASS" if ok else "FAIL", json.dumps(d))
"""),
code("""
import re
from kaggle_secrets import UserSecretsClient
token = UserSecretsClient().get_secret("NGROK_AUTHTOKEN")   # add it under Add-ons > Secrets; never printed
tunnel_log = open(f"{W}/ngrok.log", "w")
tunnel = subprocess.Popen([f"{W}/ngrok", "http", "127.0.0.1:8081", "--log", "stdout", "--authtoken", token],
                          stdout=tunnel_log, stderr=subprocess.STDOUT, start_new_session=True)
del token
url = None
for _ in range(60):
    try:
        ts = requests.get("http://127.0.0.1:4040/api/tunnels", timeout=5).json()["tunnels"]
        url = next(t["public_url"] for t in ts if t["public_url"].startswith("https://")); break
    except Exception:
        time.sleep(2)
if not url: raise SystemExit(re.sub(r"authtoken\\S*", "", open(f"{W}/ngrok.log").read()[-2000:]))
for _ in range(30):   # the public name can take a little while to resolve
    try:
        ok, d = check(url + "/runnable"); break
    except Exception as e:
        print("waiting for the tunnel:", str(e)[:100]); time.sleep(5)
print("public check", "PASS" if ok else "FAIL", json.dumps(d))
print("\\nRUNNABLE URL:", url + "/runnable")
"""),
md("""
Keep this cell running (and the tab open) until the registration leaves `pending`.
Do not interrupt or stop cells: the executor, relay and tunnel run in their own process
sessions so an interrupt no longer kills them, but a session restart does. ERROR lines while
a long batch is being scored are expected (the executor serves one batch at a time).
It checks the endpoint once a minute and stops after 10 hours.
"""),
code("""
for i in range(600):
    alive = executor.poll() is None and relay.poll() is None and tunnel.poll() is None
    try:
        ok, _ = check(url + "/runnable"); status = "PASS" if ok else "FAIL"
    except Exception as e:
        status = "ERROR " + str(e)[:80]
    print(time.strftime("%H:%M:%S"), "processes", "up" if alive else "DOWN", "| public check", status, flush=True)
    time.sleep(60)
"""),
]
nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
text = json.dumps(nb, indent=1) + "\n"
if len(sys.argv) == 5:
    for k, v in zip(("__PACKAGE_URL__", "__PACKAGE_SHA256__", "__PACKAGE_KECCAK__"), sys.argv[2:]):
        text = text.replace(k, v)
open(out, "w").write(text)
print("wrote", out)
