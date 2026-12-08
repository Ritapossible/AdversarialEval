# Executor on Kaggle

A free host for the adapter's runnable endpoint (`wasmRunnableUrl`). The network only calls it
until a registration leaves `pending` (Telegraph docs), so a notebook that runs for a few hours is
enough. No card is needed.

The notebook downloads everything from its official source and checks each file before it runs:
Go 1.25.7 (sha256), the kit at `702b82c` (git commit), the reference-aware MiniCheck foundation `ec915083…` (its `SHA256SUMS`)
and our package (sha256, then the keccak256 the executor reports). The tunnel is ngrok (the owner's free account; the authtoken is a Kaggle secret named
`NGROK_AUTHTOKEN`, never printed). Cloudflare quick tunnels were dropped on 8 Dec: they cut a
request at 100 s, and the node's 30-text batch takes about 4 minutes on one lane.
ngrok in turn closes a request after 5 minutes with no data, and on Kaggle's CPU a 30-text
batch takes just over 5 minutes (20 texts: 195 s; 30 texts cut at 300 s with ERR_NGROK_3004).
So ngrok points at `heartbeat_relay.py` on port 8081, which forwards the batch to the unmodified
executor on 8080 and sends a space every 15 s until the answer is ready (JSON allows leading
whitespace, so the node reads the executor's answer unchanged).

## Steps

1. Sign in at kaggle.com and verify a phone number (Settings → Phone verification). Without it,
   notebooks have no internet.
2. **Create → New Notebook → File → Import Notebook**, and upload
   `adversarialeval-executor.ipynb` from this folder.
3. In the right panel, set **Accelerator: None** and **Internet: On**.
4. **Run All.** The setup cell takes about 5 minutes (it downloads 1.7 GB).
5. The fifth cell prints `public check PASS` and `RUNNABLE URL: https://….trycloudflare.com/runnable`.
   That URL is registered.
6. Leave the tab open with the last cell running until the registration leaves `pending`. It prints
   a check every minute.

If the session stops before that, the URL changes. A new URL means deregistering and registering
again, so keep it running.

`tools/make_kaggle_notebook.py` writes the notebook; the copy here has the package URL and hashes
filled in once the package is committed.
