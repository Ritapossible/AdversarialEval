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
2. **Create → New Notebook → File → Import Notebook → Link**, and paste the raw GitHub link of
   `adversarialeval-executor.ipynb` from this folder.
3. **Add-ons → Secrets → Add Secret**: label `NGROK_AUTHTOKEN`, value = your ngrok authtoken, and
   tick it. A session restart detaches it; tick it again before running.
4. **Settings → Turn on internet** (the menu then reads "Turn off internet"). Accelerator: None.
5. **Save Version → Save & Run All (Commit).** A saved version runs on Kaggle's servers, so it keeps
   going when the phone sleeps or the tab closes (up to about 12 hours). An editor session stops
   when the browser does; that happened once on 8 Dec.
6. In the version's **Logs**, after about 3 minutes: `local check PASS`, `relay check PASS`,
   `public check PASS` and `RUNNABLE URL: https://…ngrok-free.dev/runnable`, then a status line
   every minute.

The free ngrok account has one fixed domain, so a restart brings back the same URL and the
registration does not change. Run only one copy at a time: the free plan allows one tunnel.
Do not interrupt cells in an editor session; the background processes are started in their own
process sessions so an interrupt no longer stops them, but a session restart does.

`tools/make_kaggle_notebook.py` writes the notebook; the copy here has the package URL and hashes
filled in once the package is committed.
