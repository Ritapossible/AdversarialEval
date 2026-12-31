# Notices and attributions

**Licence:** our code, documentation and our own preference pairs are released under the
MIT licence ([`LICENSE`](LICENSE)). Third-party material keeps its own licence, as listed
below. In particular, the advisory facts from the GitHub Advisory Database stay CC BY 4.0
and need the attribution below wherever they're reused.

## Advisory data (CC BY 4.0)

`data/sources/osv/` holds copies of advisory records fetched from the
[OSV API](https://osv.dev). All of them are **GitHub Advisory Database** records (GHSA ids),
licensed under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/)
(© GitHub, Inc. and contributors; https://github.com/github/advisory-database). They are
unmodified. The facts our preference pairs state about advisories (ids, aliases, affected
and patched versions, severity) come from these records, and every pair cites its advisory
URL in `source_url`. Version lookups also query OSV, whose PyPI records come from the
PyPA Advisory Database (CC BY 4.0, https://github.com/pypa/advisory-database).

## NVD data (truth source)

`truth-sources/cve-cvss/` reads NVD CVE records (a US government work) through the NVD CVE
API 2.0 and CIRCL Vulnerability-Lookup's mirror of the NVD feed. "This product uses NVD data
but is not endorsed or certified by the NVD." Saved test fixtures are trimmed NVD responses.

## Reused software and models

| Component | Used for | License |
|---|---|---|
| [telegraph-wasm-baseline](https://github.com/telegraphprotocol/telegraph-wasm-baseline) @ `1ed063e` | training, export, Stage 1 check, executor, remote-check client (used unmodified, fetched by `scripts/setup_kit.sh`, not vendored in git) | MIT |
| [telegraph-foundation](https://github.com/telegraphprotocol/telegraph-foundation) `modernbert-base-lora16-v1` | Foundation Model graph, engine, tokenizer (fetched, hash-checked) | see that repo |
| [answerdotai/ModernBERT-base](https://huggingface.co/answerdotai/ModernBERT-base) | base model for training and PyTorch scoring | Apache-2.0 |
| PyTorch, Hugging Face Transformers, PEFT, tokenizers, safetensors, packaging | training and scoring (pip dependencies) | BSD-3 / Apache-2.0 |
| Foundry `cast` | local signing of pool uploads and registration (user's machine) | MIT / Apache-2.0 |
| Google Fonts (Newsreader and JetBrains Mono on the website; Instrument Sans, Instrument Serif and JetBrains Mono in the anatomy figure) | website and figure typography (loaded from fonts.googleapis.com) | SIL OFL 1.1 |
| [Anatomy skill](https://github.com/wheresryan22/anatomy) (wheresryan22) | isometric kit used to draw `docs/assets/adversarialeval-anatomy.png` (`docs/assets/anatomy-figure/`) | MIT |

## AI assistance

This project was built with substantial help from an AI coding assistant (Claude): code,
documentation and the first drafts of the hand-written preference pairs. Commits it
co-authored carry a `Co-Authored-By: Claude` trailer. Every advisory fact is checked against
OSV by `tools/fetch_sources.py`, `tools/check_ids.py` and `tools/verify_generated.py`. Pool
rows are uploaded only after a human `approve` (`tools/review_pool.py`), and the headline
test set is written by two independent outside authors (drafted with AI assistance, then read
and revised by each author).

## Map data

The Cascade map of Australia (`site-src/au-map.js`, built by `tools/build_au_map.py`) is drawn from
Natural Earth 1:50m admin-1 states and provinces, which is in the public domain
(https://www.naturalearthdata.com/about/terms-of-use/).

Where listed companies operate (`site/data/sites/*.json`, built by `tools/build_sites.py`): the
sites are © OpenStreetMap contributors and that data is made available under the Open Database
Licence 1.0 (https://opendatacommons.org/licenses/odbl/1-0/); the files in `site/data/sites/` are
a derived database under the same licence. Company and brand identifiers come from Wikidata (CC0).

## Part 2 Miners: data sources and terms (31 Dec 2026)

Each Miner reads public sources live at question time and cites them in every answer. We store no
copies beyond short test fixtures. Where a licence is well established we name it; otherwise the data
is used under the provider's public terms, and the operator of each source keeps its rights.

| Miner | Sources | Terms |
|---|---|---|
| 6493 cve-facts-nvd, 7128 cve-cvss-nvd | NVD (CVE API 2.0, CIRCL mirror), CVE.org, CISA KEV, FIRST EPSS | US government works; "This product uses NVD data but is not endorsed or certified by the NVD." EPSS per FIRST's terms |
| 6494 dns-tls-facts | Cloudflare and Google DNS-over-HTTPS, a live TLS handshake, the CA's CRL/OCSP | Public resolver services; certificates and revocation data are public by design |
| 6499 ci-check-verifier | GitHub REST API (checks, statuses, Actions), GitLab API | GitHub and GitLab API terms; public repositories only |
| 6677 sanctions-list-screen | OFAC SDN and non-SDN, UN Security Council, UK Sanctions List, Canada Consolidated Autonomous Sanctions List, EU financial sanctions list | Published by each government or body for public screening; UK and Canada under their Open Government Licences |
| 6678 company-register-check | Brønnøysund Register Centre, INSEE Sirene, GLEIF | NLOD (Norway), Licence Ouverte / Etalab (France), CC0 (GLEIF) |
| 6758 sec-cyber-filings | SEC EDGAR | Public filings, used under the SEC's fair-access policy (requests carry a declared User-Agent) |
| 7043 asx-share-price, 7054 asx-announcements, 7055 asx-company-facts | The ASX's public delayed pages; Yahoo Finance as a cross-check | Used with the Telegraph team's go-ahead; delayed data, not for trading; ASX and Yahoo keep their rights |
| 7129 crypto-spot-usd | Coinbase, Kraken, Bitstamp, CoinGecko, Coinpaprika, DefiLlama public APIs | Each provider's public API terms |
| 7130 fx-now-usd | ECB rates via Frankfurter, Coinbase, Kraken, ExchangeRate-API open endpoint, FloatRates | ECB data free to reuse with the source named; others under their public terms |
| 7384 us-share-price | Yahoo Finance chart quote, TradingView scanner | Their public terms; delayed or last price, not for trading |
| 7385 gas-price-rpc | Public JSON-RPC endpoints (chain foundations, PublicNode and others, about 50 EVM networks), mempool.space and Blockstream (Bitcoin), Solana public RPC | Public RPC services under their own terms |
| 7386 threat-intel-feeds | abuse.ch URLhaus and Feodo Tracker, OpenPhish community feed, Phishing Army, malware-filter lists, Spamhaus DROP, Tor exit list, Cloudflare and Control D malware-filtering DNS, CIRCL hashlookup | Each feed's published terms (community or non-commercial use where stated) |

Serving cost to users: free when called directly; $0.01 per answer through Telegraph. Our hosting is
Vercel serverless functions; no source above charges us.
