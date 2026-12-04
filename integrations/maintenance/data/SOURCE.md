# Source: Backblaze Hard Drive Data

- `snap-train.json.gz`: the fleet on 15 Jul 2025 (322,402 drives) with outcomes through 30 Sep 2025, from `data_Q3_2025.zip`.
- `snap-test.json.gz`: the fleet on 15 Oct 2025 (334,360 drives) with outcomes through 31 Dec 2025, from `data_Q4_2025.zip`.
- `afr-q3.json`: each model's annualized failure rate over Q3 2025, computed from the same data (failures / drive-days x 365).

Data: Backblaze, Inc., Hard Drive Data and Stats (https://www.backblaze.com/cloud-storage/resources/hard-drive-test-data),
used with attribution as Backblaze asks. The zips' SHA-256 are in `SOURCE-SHA256.txt`. Rebuild with
`integrations/maintenance/backblaze.py` (`snapshot()` and `model_afr()`).
