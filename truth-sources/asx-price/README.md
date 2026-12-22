# STOCK_PRICE_ASX_EQUITY truth source v1

`GET https://adversarialeval.vercel.app/api/truth_asx?ticker=BHP` →
`{"ticker", "price_aud": 57.55, "company", "source", "source_url", "fetched_at"}`

The function is `site/api/truth_asx.py`. It returns the ASX's own last price (`priceLast` from the
quote service behind asx.com.au) and nothing else: no fallback and no second source, so the
reference has one meaning. A code that is not listed answers 404, a malformed one 400, and an
unreachable exchange service 503 (the node drops all three). Answers are cached for 60 seconds.

It shares no code with our ASX Miner (`providers/services/asxquote.py`), which also cross-checks
Yahoo Finance. The docs allow one address to run a Miner and upload a truth source; the node uses
the median of up to three truth sources from at least three contributors, so ours alone cannot set
the reference.

## Checks (22 Dec, live)

BHP 57.55, CBA 158.74, CSL 196.36, NAB 35.40, WBC 33.54 (equal to Yahoo Finance's quote on all
five); XYZQ → 404; `bad code!` → 400.

## Upload

`python truth-sources/asx-price/make_item.py` checks the deployed API and writes `items.txt`.
Upload it on Anjoman: Evaluators, Contribute evaluation material, tick STOCK_PRICE_ASX_EQUITY,
Upload a file, then Sign and upload. The intent must be registered first.
